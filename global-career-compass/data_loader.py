import logging
import os
from typing import Any, Dict, List, Optional

import pandas as pd

logger = logging.getLogger(__name__)

# 주요 OECD 회원국 한국어 이름 매핑 (원자료 Reference area 영문명과 함께 제공)
COUNTRY_NAME_KO: Dict[str, str] = {
    "AUS": "호주",
    "AUT": "오스트리아",
    "BEL": "벨기에",
    "CAN": "캐나다",
    "CHE": "스위스",
    "CHL": "칠레",
    "COL": "콜롬비아",
    "CRI": "코스타리카",
    "CZE": "체코",
    "DEU": "독일",
    "DNK": "덴마크",
    "ESP": "스페인",
    "EST": "에스토니아",
    "FIN": "핀란드",
    "FRA": "프랑스",
    "GBR": "영국",
    "GRC": "그리스",
    "HUN": "헝가리",
    "IRL": "아일랜드",
    "ISL": "아이슬란드",
    "ISR": "이스라엘",
    "ITA": "이탈리아",
    "JPN": "일본",
    "KOR": "한국",
    "LTU": "리투아니아",
    "LUX": "룩셈부르크",
    "LVA": "라트비아",
    "MEX": "멕시코",
    "NLD": "네덜란드",
    "NOR": "노르웨이",
    "NZL": "뉴질랜드",
    "POL": "폴란드",
    "PRT": "포르투갈",
    "SVK": "슬로바키아",
    "SVN": "슬로베니아",
    "SWE": "스웨덴",
    "TUR": "튀르키예",
    "USA": "미국",
}

# 워킹홀리데이/해외취업 주요 관심 타겟 국가 코드
WORKING_HOLIDAY_TARGETS = ["AUS", "CAN", "JPN", "DEU", "GBR", "NZL", "FRA", "IRL", "USA"]

FILES = {
    "wage": "나라별 실질 최저임금.csv",
    "labour": "청년 고용 및 실업률.csv",
    "temp": "청년 임시직 고용.csv",
}


def _resolve_data_dir(data_dir: Optional[str] = None) -> str:
    base = data_dir or os.getenv("DATA_DIR", "data")
    if not os.path.isabs(base):
        base = os.path.join(os.path.dirname(os.path.abspath(__file__)), base)
    return base


def _read_csv_readonly(filepath: str) -> pd.DataFrame:
    """원자료 CSV를 읽기 전용으로 로드한다. 절대 원본을 수정하지 않는다."""
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"원자료 파일을 찾을 수 없습니다: {filepath}")
    df = pd.read_csv(filepath, encoding="utf-8-sig")
    return df


def _load_wage_metrics(filepath: str) -> Dict[str, Dict[str, Any]]:
    """PPP 기준 연간/시간당 실질 최저임금(최신 연도)을 국가코드별로 추출한다."""
    df = _read_csv_readonly(filepath)
    df["TIME_PERIOD"] = pd.to_numeric(df["TIME_PERIOD"], errors="coerce")
    df["OBS_VALUE"] = pd.to_numeric(df["OBS_VALUE"], errors="coerce")

    ppp_annual = df[(df["UNIT_MEASURE"] == "USD_PPP") & (df["PAY_PERIOD"] == "A")].dropna(
        subset=["REF_AREA", "TIME_PERIOD", "OBS_VALUE"]
    )
    ppp_hourly = df[(df["UNIT_MEASURE"] == "USD_PPP") & (df["PAY_PERIOD"] == "H")].dropna(
        subset=["REF_AREA", "TIME_PERIOD", "OBS_VALUE"]
    )

    latest_annual = (
        ppp_annual.sort_values("TIME_PERIOD")
        .groupby("REF_AREA", as_index=False)
        .last()
    )
    latest_hourly = (
        ppp_hourly.sort_values("TIME_PERIOD")
        .groupby("REF_AREA", as_index=False)
        .last()
        .set_index("REF_AREA")
    )

    result: Dict[str, Dict[str, Any]] = {}
    for _, row in latest_annual.iterrows():
        code = str(row["REF_AREA"]).strip()
        hourly_val = (
            round(float(latest_hourly.loc[code, "OBS_VALUE"]), 2)
            if code in latest_hourly.index
            else None
        )
        result[code] = {
            "name_en": str(row["Reference area"]).strip(),
            "real_wage_ppp": round(float(row["OBS_VALUE"]), 1),
            "real_wage_hourly_ppp": hourly_val,
            "wage_year": int(row["TIME_PERIOD"]),
        }

    logger.info(
        "[DATA] %s 읽기 완료 | 전체 %d행 -> 필터(USD_PPP, Annual/Hourly) -> %d개국 최신 연도(%d~%d) 추출",
        os.path.basename(filepath),
        len(df),
        len(result),
        int(latest_annual["TIME_PERIOD"].min()),
        int(latest_annual["TIME_PERIOD"].max()),
    )
    return result


def _load_labour_metrics(filepath: str) -> Dict[str, Dict[str, Any]]:
    """15~29세 청년층(SEX=_T)의 최신 연도 취업 비중(EMP/LF)과 실업률(UNE/LF)을 계산한다."""
    df = _read_csv_readonly(filepath)
    df["TIME_PERIOD"] = pd.to_numeric(df["TIME_PERIOD"], errors="coerce")
    df["OBS_VALUE"] = pd.to_numeric(df["OBS_VALUE"], errors="coerce")

    sub = df[df["SEX"] == "_T"].dropna(
        subset=["REF_AREA", "TIME_PERIOD", "LABOUR_FORCE_STATUS", "OBS_VALUE"]
    )

    # 국가별-연도별 피벗하여 EMP, LF, UNE가 모두 있는 최신 연도 선택
    pivoted = sub.pivot_table(
        index=["REF_AREA", "Reference area", "TIME_PERIOD"],
        columns="LABOUR_FORCE_STATUS",
        values="OBS_VALUE",
        aggfunc="first",
    ).reset_index()

    pivoted = pivoted.dropna(subset=["EMP", "LF", "UNE"])
    pivoted = pivoted[pivoted["LF"] > 0]
    latest = (
        pivoted.sort_values("TIME_PERIOD")
        .groupby("REF_AREA", as_index=False)
        .last()
    )

    result: Dict[str, Dict[str, Any]] = {}
    for _, row in latest.iterrows():
        code = str(row["REF_AREA"]).strip()
        lf = float(row["LF"])
        emp = float(row["EMP"])
        une = float(row["UNE"])
        result[code] = {
            "name_en": str(row["Reference area"]).strip(),
            "employment_rate": round((emp / lf) * 100.0, 2),
            "unemployment_rate": round((une / lf) * 100.0, 2),
            "labour_year": int(row["TIME_PERIOD"]),
        }

    logger.info(
        "[DATA] %s 읽기 완료 | 전체 %d행 -> 필터(SEX=_T, AGE=Y15T29) 피벗(EMP/LF/UNE) -> %d개국 최신 연도(%d~%d) 실업률·취업비중 계산",
        os.path.basename(filepath),
        len(df),
        len(result),
        int(latest["TIME_PERIOD"].min()),
        int(latest["TIME_PERIOD"].max()),
    )
    return result


def _load_temp_metrics(filepath: str) -> Dict[str, Dict[str, Any]]:
    """15~24세 청년 임시직 비중(%, 최신 연도)을 국가코드별로 추출한다."""
    df = _read_csv_readonly(filepath)
    df["TIME_PERIOD"] = pd.to_numeric(df["TIME_PERIOD"], errors="coerce")
    df["OBS_VALUE"] = pd.to_numeric(df["OBS_VALUE"], errors="coerce")

    sub = df.dropna(subset=["REF_AREA", "TIME_PERIOD", "OBS_VALUE"])
    latest = (
        sub.sort_values("TIME_PERIOD")
        .groupby("REF_AREA", as_index=False)
        .last()
    )

    result: Dict[str, Dict[str, Any]] = {}
    for _, row in latest.iterrows():
        code = str(row["REF_AREA"]).strip()
        result[code] = {
            "name_en": str(row["Reference area"]).strip(),
            "temp_employment_rate": round(float(row["OBS_VALUE"]), 2),
            "temp_year": int(row["TIME_PERIOD"]),
        }

    logger.info(
        "[DATA] %s 읽기 완료 | 전체 %d행 -> 필터(AGE=Y15T24, SEX=_T) -> %d개국 최신 연도(%d~%d) 임시직 비중 추출",
        os.path.basename(filepath),
        len(df),
        len(result),
        int(latest["TIME_PERIOD"].min()),
        int(latest["TIME_PERIOD"].max()),
    )
    return result


def load_all_countries(data_dir: Optional[str] = None) -> List[Dict[str, Any]]:
    """3개 OECD 원자료 파일을 읽어 국가별 표준 JSON 리스트로 병합 반환한다."""
    resolved_dir = _resolve_data_dir(data_dir)
    wage_map = _load_wage_metrics(os.path.join(resolved_dir, FILES["wage"]))
    labour_map = _load_labour_metrics(os.path.join(resolved_dir, FILES["labour"]))
    temp_map = _load_temp_metrics(os.path.join(resolved_dir, FILES["temp"]))

    all_codes = sorted(set(wage_map.keys()) | set(labour_map.keys()) | set(temp_map.keys()))
    countries: List[Dict[str, Any]] = []

    for code in all_codes:
        w = wage_map.get(code, {})
        l = labour_map.get(code, {})
        t = temp_map.get(code, {})

        name_en = l.get("name_en") or w.get("name_en") or t.get("name_en") or code
        name_ko = COUNTRY_NAME_KO.get(code, name_en)

        emp_rate = l.get("employment_rate")
        une_rate = l.get("unemployment_rate")
        wage_ppp = w.get("real_wage_ppp")
        temp_rate = t.get("temp_employment_rate")
        has_all_metrics = all(
            v is not None for v in (emp_rate, une_rate, wage_ppp, temp_rate)
        )

        countries.append(
            {
                "code": code,
                "name_ko": name_ko,
                "name_en": name_en,
                "is_korea": code == "KOR",
                "is_wh_target": code in WORKING_HOLIDAY_TARGETS,
                "has_all_metrics": has_all_metrics,
                "employment_rate": emp_rate,
                "unemployment_rate": une_rate,
                "labour_year": l.get("labour_year"),
                "real_wage_ppp": wage_ppp,
                "real_wage_hourly_ppp": w.get("real_wage_hourly_ppp"),
                "wage_year": w.get("wage_year"),
                "temp_employment_rate": temp_rate,
                "temp_year": t.get("temp_year"),
            }
        )

    logger.info("[DATA] 전체 국가 통합 완료 (총 %d개국)", len(countries))
    return countries


def _calc_diff(val: Optional[float], base: Optional[float], decimals: int = 2) -> Optional[float]:
    if val is None or base is None:
        return None
    return round(val - base, decimals)


def compare_with_korea(
    selected_codes: List[str],
    data_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """한국(KOR)을 기준선으로 선택 국가들의 4대 지표 및 한국 대비 격차를 계산한다."""
    countries = load_all_countries(data_dir)
    by_code = {c["code"]: c for c in countries}

    korea = by_code.get("KOR")
    if korea is None:
        raise ValueError("원자료에서 기준국 한국(KOR) 데이터를 찾을 수 없습니다.")

    clean_codes: List[str] = []
    for raw in selected_codes:
        code = str(raw).strip().upper()
        if code and code != "KOR" and code in by_code and code not in clean_codes:
            clean_codes.append(code)

    comparisons: List[Dict[str, Any]] = []
    for code in clean_codes:
        target = by_code[code]
        comparisons.append(
            {
                **target,
                "diff_vs_korea": {
                    "employment_rate": _calc_diff(
                        target["employment_rate"], korea["employment_rate"], 2
                    ),
                    "unemployment_rate": _calc_diff(
                        target["unemployment_rate"], korea["unemployment_rate"], 2
                    ),
                    "real_wage_ppp": _calc_diff(
                        target["real_wage_ppp"], korea["real_wage_ppp"], 1
                    ),
                    "temp_employment_rate": _calc_diff(
                        target["temp_employment_rate"], korea["temp_employment_rate"], 2
                    ),
                },
            }
        )

    logger.info("[CALC] 한국 대비 격차 계산 완료 (비교 국가=%s)", clean_codes)

    best_wage = max(
        (c for c in comparisons if c["real_wage_ppp"] is not None),
        key=lambda x: x["real_wage_ppp"],
        default=None,
    )
    best_emp = max(
        (c for c in comparisons if c["employment_rate"] is not None),
        key=lambda x: x["employment_rate"],
        default=None,
    )
    best_stab = min(
        (c for c in comparisons if c["temp_employment_rate"] is not None),
        key=lambda x: x["temp_employment_rate"],
        default=None,
    )

    process_steps = [
        {
            "step": "1단계 · 원자료 탐색",
            "detail": (
                f"data/ 폴더의 3개 CSV에서 기준국 한국(KOR)과 선택 국가 {len(comparisons)}개국"
                f"({', '.join(clean_codes)})의 최신 연도 지표를 읽기 전용으로 추출했습니다."
            ),
        },
        {
            "step": "2단계 · 한국(KOR) 기준선 대비 격차 계산",
            "detail": (
                f"한국 기준(취업비중 {korea['employment_rate']}%, 실업률 {korea['unemployment_rate']}%, "
                f"PPP 실질임금 ${korea['real_wage_ppp']:,}, 임시직 {korea['temp_employment_rate']}%)에서 "
                f"각 국가 값을 빼서 ±%p 및 ±USD 격차를 산출했습니다."
            ),
        },
        {
            "step": "3단계 · 비교 결론",
            "detail": (
                (f"실질임금 최고: {best_wage['name_ko']} (${best_wage['real_wage_ppp']:,}) | " if best_wage else "")
                + (f"취업비중 최고: {best_emp['name_ko']} ({best_emp['employment_rate']}%) | " if best_emp else "")
                + (f"고용안정성 최고(임시직 최저): {best_stab['name_ko']} ({best_stab['temp_employment_rate']}%)" if best_stab else "")
            ).strip(" | "),
        },
    ]

    return {
        "korea": korea,
        "comparisons": comparisons,
        "process_steps": process_steps,
    }


RANKING_METRICS = {
    "real_wage_ppp": {"label": "PPP 실질 최저임금 (USD)", "descending": True},
    "employment_rate": {"label": "청년 취업 비중 (%)", "descending": True},
    "unemployment_rate": {"label": "청년 실업률 (%)", "descending": False},
    "temp_employment_rate": {"label": "청년 임시직 비중 (%)", "descending": False},
}


def get_rankings(
    metric: str = "real_wage_ppp",
    wh_only: bool = False,
    complete_only: bool = False,
    data_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """지표별로 전체(또는 워홀 주요국/완전 데이터 국가) OECD 국가 순위 데이터를 계산해 반환한다."""
    if metric not in RANKING_METRICS:
        raise ValueError(f"지원하지 않는 정렬 지표입니다: {metric}")

    cfg = RANKING_METRICS[metric]
    countries = load_all_countries(data_dir)
    if wh_only:
        countries = [c for c in countries if c["is_wh_target"] or c["is_korea"]]
    if complete_only:
        countries = [c for c in countries if c["has_all_metrics"]]

    valid = [c for c in countries if c.get(metric) is not None]
    missing = [c for c in countries if c.get(metric) is None]

    valid.sort(key=lambda c: float(c[metric]), reverse=cfg["descending"])

    ranked: List[Dict[str, Any]] = []
    for idx, item in enumerate(valid, start=1):
        ranked.append({**item, "rank": idx})
    for item in missing:
        ranked.append({**item, "rank": None})

    logger.info(
        "[CALC] 지표별 OECD 순위 계산 완료 (metric=%s, wh_only=%s, valid=%d, missing=%d)",
        metric,
        wh_only,
        len(valid),
        len(missing),
    )

    top1 = valid[0] if valid else None
    kor_row = next((x for x in ranked if x["is_korea"]), None)
    direction_txt = "높을수록 상위(내림차순)" if cfg["descending"] else "낮을수록 상위(오름차순)"
    filter_parts = []
    if wh_only:
        filter_parts.append("워홀/해외취업 주요국+한국")
    if complete_only:
        filter_parts.append("4대 지표 모두 보유 국가")
    scope_txt = ", ".join(filter_parts) if filter_parts else "전체 OECD 국가"

    process_steps = [
        {
            "step": "1단계 · 비교 대상 필터링",
            "detail": f"[{scope_txt}] 조건으로 {len(ranked)}개국을 추렸으며, 이 중 '{cfg['label']}' 보유 국가는 {len(valid)}개국(결측 {len(missing)}개국)입니다.",
        },
        {
            "step": "2단계 · 순위 정렬 기준 적용",
            "detail": f"'{cfg['label']}' 지표를 {direction_txt} 기준으로 정렬해 1위~{len(valid)}위 순위를 매겼습니다.",
        },
        {
            "step": "3단계 · 순위 결론",
            "detail": (
                (f"1위: {top1['name_ko']}({top1['code']}, {top1[metric]})" if top1 else "데이터 없음")
                + (
                    f" / 기준국 한국(KOR): {kor_row['rank']}위 ({kor_row[metric]})"
                    if kor_row and kor_row["rank"] is not None
                    else " / 한국(KOR): 해당 지표 없음"
                )
            ),
        },
    ]

    return {
        "metric": metric,
        "metric_label": cfg["label"],
        "descending": cfg["descending"],
        "wh_only": wh_only,
        "total": len(ranked),
        "rankings": ranked,
        "process_steps": process_steps,
    }


def _min_max_score(value: float, min_val: float, max_val: float, reverse: bool = False) -> float:
    if max_val == min_val:
        return 100.0
    ratio = (value - min_val) / (max_val - min_val)
    if reverse:
        ratio = 1.0 - ratio
    return ratio * 100.0


def recommend_countries(
    weights: Dict[str, Any],
    top_n: int = 5,
    data_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """지표별 Min-Max 정규화와 사용자 가중치를 반영해 맞춤형 OECD 국가 TOP N을 추천한다."""
    w_jobs_raw = max(0.0, float(weights.get("jobs", 0)))
    w_wage_raw = max(0.0, float(weights.get("wage", 0)))
    w_stab_raw = max(0.0, float(weights.get("stability", 0)))
    total_w = w_jobs_raw + w_wage_raw + w_stab_raw

    if total_w <= 0:
        raise ValueError("최소 하나 이상의 가중치를 0보다 크게 설정해야 합니다.")

    w_jobs = w_jobs_raw / total_w
    w_wage = w_wage_raw / total_w
    w_stab = w_stab_raw / total_w

    countries = load_all_countries(data_dir)
    required = ("employment_rate", "unemployment_rate", "real_wage_ppp", "temp_employment_rate")
    complete = [c for c in countries if all(c.get(k) is not None for k in required)]

    if not complete:
        raise ValueError("추천 점수를 계산할 수 있는 완전한 데이터가 없습니다.")

    bounds = {}
    for k in required:
        vals = [float(c[k]) for c in complete]
        bounds[k] = (min(vals), max(vals))

    scored: List[Dict[str, Any]] = []
    for c in complete:
        emp_s = _min_max_score(float(c["employment_rate"]), *bounds["employment_rate"], reverse=False)
        une_s = _min_max_score(float(c["unemployment_rate"]), *bounds["unemployment_rate"], reverse=True)
        jobs_score = round((emp_s + une_s) / 2.0, 2)
        wage_score = round(_min_max_score(float(c["real_wage_ppp"]), *bounds["real_wage_ppp"], reverse=False), 2)
        stability_score = round(
            _min_max_score(float(c["temp_employment_rate"]), *bounds["temp_employment_rate"], reverse=True),
            2,
        )
        total_score = round(w_jobs * jobs_score + w_wage * wage_score + w_stab * stability_score, 2)

        scored.append(
            {
                **c,
                "scores": {
                    "jobs": jobs_score,
                    "wage": wage_score,
                    "stability": stability_score,
                    "total": total_score,
                },
            }
        )

    scored.sort(key=lambda x: x["scores"]["total"], reverse=True)
    for idx, item in enumerate(scored, start=1):
        item["recommend_rank"] = idx

    top_list = scored[:top_n]
    korea_info = next((x for x in scored if x["is_korea"]), None)

    if top_list:
        t1 = top_list[0]
        s1 = t1["scores"]
        logger.info(
            "[CALC] 정규화 가중치 점수 계산 완료 | 대상=%d개국 | 1위 %s: %.2f×%.2f(취업) + %.2f×%.2f(임금) + %.2f×%.2f(안정) = %.2f점",
            len(scored),
            t1["code"],
            w_jobs,
            s1["jobs"],
            w_wage,
            s1["wage"],
            w_stab,
            s1["stability"],
            s1["total"],
        )
    process_steps = [
        {
            "step": "1단계 · 평가 대상 선별",
            "detail": f"전체 {len(countries)}개국 중 4대 지표(취업비중·실업률·PPP 실질임금·임시직비중)가 모두 존재하는 {len(scored)}개국을 선별했습니다.",
        },
        {
            "step": "2단계 · 지표별 Min-Max 정규화 (0~100점)",
            "detail": (
                f"취업비중({bounds['employment_rate'][0]}~{bounds['employment_rate'][1]}%), "
                f"실업률({bounds['unemployment_rate'][0]}~{bounds['unemployment_rate'][1]}%, 역방향), "
                f"PPP 실질임금(${bounds['real_wage_ppp'][0]:,}~${bounds['real_wage_ppp'][1]:,}), "
                f"임시직비중({bounds['temp_employment_rate'][0]}~{bounds['temp_employment_rate'][1]}%, 역방향) 범위로 0~100점 변환했습니다."
            ),
        },
        {
            "step": "3단계 · 사용자 가중치 합산",
            "detail": (
                f"입력 가중치를 비율로 정규화(취업 {round(w_jobs*100,1)}% + 임금 {round(w_wage*100,1)}% + 안정성 {round(w_stab*100,1)}%)해 "
                "각 국가의 종합 점수를 계산했습니다."
            ),
        },
    ]
    if top_list:
        t1 = top_list[0]
        s1 = t1["scores"]
        kor_txt = (
            f"한국(KOR)은 {korea_info['recommend_rank']}위({korea_info['scores']['total']}점)입니다."
            if korea_info
            else ""
        )
        process_steps.append(
            {
                "step": "4단계 · 최종 추천 결론",
                "detail": (
                    f"1위 {t1['name_ko']}({t1['code']}) = "
                    f"{round(w_jobs,2)}×{s1['jobs']}(취업) + {round(w_wage,2)}×{s1['wage']}(임금) + {round(w_stab,2)}×{s1['stability']}(안정) "
                    f"= {s1['total']}점. {kor_txt}"
                ),
            }
        )

    return {
        "normalized_weights": {
            "jobs": round(w_jobs * 100, 1),
            "wage": round(w_wage * 100, 1),
            "stability": round(w_stab * 100, 1),
        },
        "evaluated_count": len(scored),
        "top_countries": top_list,
        "korea": korea_info,
        "process_steps": process_steps,
    }


def _extract_matching_rows(
    filepath: str,
    code: str,
    condition_fn,
    keep_cols: List[str],
) -> List[Dict[str, Any]]:
    """원자료 CSV에서 조건에 맞는 원본 행과 실제 CSV 줄 번호(헤더=1 기준)를 추출한다."""
    df = _read_csv_readonly(filepath)
    df = df.copy()
    df["_csv_line"] = df.index + 2  # 헤더(1행) + 0-based index
    matched = df[(df["REF_AREA"].astype(str).str.strip() == code) & condition_fn(df)]
    rows: List[Dict[str, Any]] = []
    for _, r in matched.iterrows():
        item = {"csv_line": int(r["_csv_line"])}
        for col in keep_cols:
            val = r.get(col)
            item[col] = None if pd.isna(val) else val
        rows.append(item)
    return rows


def get_country_raw_evidence(code: str, data_dir: Optional[str] = None) -> Dict[str, Any]:
    """특정 국가 코드의 지표가 어느 원자료 파일의 몇 번째 줄에서 계산되었는지 원본 행을 반환한다."""
    clean_code = str(code).strip().upper()
    countries = load_all_countries(data_dir)
    summary = next((c for c in countries if c["code"] == clean_code), None)
    if summary is None:
        raise ValueError(f"국가 코드를 찾을 수 없습니다: {clean_code}")

    resolved_dir = _resolve_data_dir(data_dir)

    # 1. 실질 최저임금 원본 행 (최신 연도, USD_PPP)
    wage_rows: List[Dict[str, Any]] = []
    wage_calc = "원자료에 해당 국가의 법정 실질 최저임금 데이터가 없습니다."
    if summary["wage_year"] is not None:
        wage_rows = _extract_matching_rows(
            os.path.join(resolved_dir, FILES["wage"]),
            clean_code,
            lambda d: (
                (d["UNIT_MEASURE"] == "USD_PPP")
                & (pd.to_numeric(d["TIME_PERIOD"], errors="coerce") == summary["wage_year"])
            ),
            ["REF_AREA", "Reference area", "UNIT_MEASURE", "PAY_PERIOD", "BASE_PER", "TIME_PERIOD", "OBS_VALUE"],
        )
        ann = next((r for r in wage_rows if r.get("PAY_PERIOD") == "A"), None)
        hr = next((r for r in wage_rows if r.get("PAY_PERIOD") == "H"), None)
        if ann:
            wage_calc = (
                f"연간(PAY_PERIOD=A, {ann['csv_line']}행) OBS_VALUE = {ann['OBS_VALUE']} -> {summary['real_wage_ppp']} USD (PPP)"
                + (
                    f" | 시간당(PAY_PERIOD=H, {hr['csv_line']}행) = {summary['real_wage_hourly_ppp']} USD"
                    if hr
                    else ""
                )
            )

    # 2. 청년 고용 및 실업률 원본 행 (최신 연도, SEX=_T)
    labour_rows: List[Dict[str, Any]] = []
    labour_calc = "원자료에 해당 국가의 청년 고용/실업 데이터가 없습니다."
    if summary["labour_year"] is not None:
        labour_rows = _extract_matching_rows(
            os.path.join(resolved_dir, FILES["labour"]),
            clean_code,
            lambda d: (
                (d["SEX"] == "_T")
                & (pd.to_numeric(d["TIME_PERIOD"], errors="coerce") == summary["labour_year"])
            ),
            ["REF_AREA", "Reference area", "AGE", "SEX", "LABOUR_FORCE_STATUS", "TIME_PERIOD", "OBS_VALUE", "Unit multiplier"],
        )
        emp_r = next((r for r in labour_rows if r.get("LABOUR_FORCE_STATUS") == "EMP"), None)
        lf_r = next((r for r in labour_rows if r.get("LABOUR_FORCE_STATUS") == "LF"), None)
        une_r = next((r for r in labour_rows if r.get("LABOUR_FORCE_STATUS") == "UNE"), None)
        if emp_r and lf_r and une_r:
            labour_calc = (
                f"취업 비중 = EMP({emp_r['OBS_VALUE']}, {emp_r['csv_line']}행) ÷ LF({lf_r['OBS_VALUE']}, {lf_r['csv_line']}행) × 100 = {summary['employment_rate']}% | "
                f"실업률 = UNE({une_r['OBS_VALUE']}, {une_r['csv_line']}행) ÷ LF({lf_r['OBS_VALUE']}) × 100 = {summary['unemployment_rate']}%"
            )

    # 3. 청년 임시직 고용 원본 행 (최신 연도)
    temp_rows: List[Dict[str, Any]] = []
    temp_calc = "원자료에 해당 국가의 청년 임시직 데이터가 없습니다."
    if summary["temp_year"] is not None:
        temp_rows = _extract_matching_rows(
            os.path.join(resolved_dir, FILES["temp"]),
            clean_code,
            lambda d: pd.to_numeric(d["TIME_PERIOD"], errors="coerce") == summary["temp_year"],
            ["REF_AREA", "Reference area", "AGE", "SEX", "WORKER_STATUS", "TIME_PERIOD", "OBS_VALUE", "Unit of measure"],
        )
        if temp_rows:
            tr = temp_rows[0]
            temp_calc = f"임시직 비중({tr['TIME_PERIOD']}년, {tr['csv_line']}행) OBS_VALUE = {tr['OBS_VALUE']} -> {summary['temp_employment_rate']}%"

    logger.info("[DATA] %s 원자료 근거 행 조회 완료 (임금=%d행, 고용=%d행, 임시직=%d행)", clean_code, len(wage_rows), len(labour_rows), len(temp_rows))
    return {
        "summary": summary,
        "sources": [
            {
                "title": "1. PPP 실질 최저임금",
                "filename": FILES["wage"],
                "formula": "UNIT_MEASURE='USD_PPP', PAY_PERIOD='A'(연간) / 'H'(시간당) 최신 연도 값 그대로 사용",
                "calculation_detail": wage_calc,
                "rows": wage_rows,
            },
            {
                "title": "2. 청년 취업 비중 & 실업률",
                "filename": FILES["labour"],
                "formula": "취업 비중(%) = (EMP / LF) × 100, 실업률(%) = (UNE / LF) × 100 (SEX='_T', AGE='Y15T29')",
                "calculation_detail": labour_calc,
                "rows": labour_rows,
            },
            {
                "title": "3. 청년 임시직 비중",
                "filename": FILES["temp"],
                "formula": "AGE='Y15T24', SEX='_T' 최신 연도 OBS_VALUE(%) 그대로 사용",
                "calculation_detail": temp_calc,
                "rows": temp_rows,
            },
        ],
    }


def check_data_files(data_dir: Optional[str] = None) -> Dict[str, Any]:
    """data/ 폴더 내 원자료 파일 존재 여부 및 상태를 반환한다."""
    resolved_dir = _resolve_data_dir(data_dir)
    status = {}
    for key, fname in FILES.items():
        fpath = os.path.join(resolved_dir, fname)
        status[key] = {
            "filename": fname,
            "exists": os.path.isfile(fpath),
            "size_bytes": os.path.getsize(fpath) if os.path.isfile(fpath) else 0,
        }
    return {"data_dir": resolved_dir, "files": status}
