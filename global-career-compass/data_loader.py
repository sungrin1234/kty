from functools import lru_cache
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
    "sector": "EMP_3EMP_SEX_AGE_ECO_NB_A_OECD_2023_2025.csv",
}

ILO_NAME_TO_CODE: Dict[str, str] = {
    "Republic of Korea": "KOR",
    "Slovakia": "SVK",
    "United Kingdom of Great Britain and Northern Ireland": "GBR",
    "United States of America": "USA",
}

SECTOR_OPTIONS: List[Dict[str, str]] = [
    {"key": "I. Accommodation and food service activities", "label_ko": "숙박·음식점업 (워홀 인기)"},
    {"key": "G. Wholesale and retail trade; repair of motor vehicles and motorcycles", "label_ko": "도·소매업 (리테일)"},
    {"key": "A. Agriculture; forestry and fishing", "label_ko": "농림어업 (워홀 농장)"},
    {"key": "J. Information and communication", "label_ko": "IT·정보통신"},
    {"key": "M. Professional, scientific and technical activities", "label_ko": "전문·과학·기술"},
    {"key": "C. Manufacturing", "label_ko": "제조업"},
    {"key": "F. Construction", "label_ko": "건설업"},
    {"key": "K. Financial and insurance activities", "label_ko": "금융·보험업"},
    {"key": "H. Transportation and storage", "label_ko": "운수·창고업"},
    {"key": "P. Education", "label_ko": "교육 서비스업"},
    {"key": "Q. Human health and social work activities", "label_ko": "보건·사회복지"},
    {"key": "R. Arts, entertainment and recreation", "label_ko": "예술·여가·스포츠"},
    {"key": "N. Administrative and support service activities", "label_ko": "사업지원 서비스업"},
    {"key": "O. Public administration and defence; compulsory social security", "label_ko": "공공행정"},
]
SECTOR_LABEL_MAP: Dict[str, str] = {s["key"]: s["label_ko"] for s in SECTOR_OPTIONS}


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

    # 4. 산업별·연령별 청년 취업 산업 TOP 3 (새 원자료)
    top_sectors = get_country_top_sectors(clean_code, top_n=3, data_dir=data_dir)

    logger.info("[DATA] %s 원자료 근거 행 조회 완료 (임금=%d행, 고용=%d행, 임시직=%d행, TOP산업=%d개)", clean_code, len(wage_rows), len(labour_rows), len(temp_rows), len(top_sectors))
    return {
        "summary": summary,
        "top_sectors": top_sectors,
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


@lru_cache(maxsize=2)
def _load_sector_df_cached(filepath: str) -> pd.DataFrame:
    """9.5MB ILOSTAT 산업별 청년 취업 원자료 CSV를 읽기 전용으로 캐싱 로드한다."""
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"산업별 원자료 파일을 찾을 수 없습니다: {filepath}")
    df = pd.read_csv(filepath, encoding="utf-8-sig", low_memory=False)
    df["time"] = pd.to_numeric(df["time"], errors="coerce")
    df["obs_value"] = pd.to_numeric(df["obs_value"], errors="coerce")
    logger.info("[DATA] %s 캐시 로드 완료 (전체 %d행)", os.path.basename(filepath), len(df))
    return df


def _map_ilo_country_codes(data_dir: Optional[str] = None) -> Dict[str, Dict[str, Any]]:
    countries = load_all_countries(data_dir)
    by_en = {c["name_en"]: c for c in countries}
    by_code = {c["code"]: c for c in countries}
    mapping: Dict[str, Dict[str, Any]] = {}
    for name_en, c in by_en.items():
        mapping[name_en] = c
    for ilo_name, code in ILO_NAME_TO_CODE.items():
        if code in by_code:
            mapping[ilo_name] = by_code[code]
    return mapping


def get_country_top_sectors(
    code: str,
    top_n: int = 3,
    data_dir: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """특정 국가의 15~29세 청년 취업자 수 기준 상위 N개 세부 산업(ISIC-Rev.4)을 반환한다."""
    resolved_dir = _resolve_data_dir(data_dir)
    filepath = os.path.join(resolved_dir, FILES["sector"])
    if not os.path.isfile(filepath):
        return []

    df = _load_sector_df_cached(filepath)
    code_map = _map_ilo_country_codes(data_dir)
    target_names = [name for name, info in code_map.items() if info["code"] == code]
    if not target_names:
        return []

    sub = df[
        (df["ref_area.label"].isin(target_names))
        & (df["sex.label"] == "Total")
        & (df["classif1.label"] == "Age (Youth bands): 15-29")
    ].dropna(subset=["time", "obs_value"])
    if sub.empty:
        return []

    latest_yr = int(sub["time"].max())
    yr_sub = sub[sub["time"] == latest_yr]

    tot_row = yr_sub[yr_sub["classif2.label"] == "Economic activity (ISIC-Rev.4): Total"]
    total_emp = float(tot_row["obs_value"].iloc[0]) if not tot_row.empty else 0.0
    if total_emp <= 0:
        return []

    prefix = "Economic activity (ISIC-Rev.4): "
    isic = yr_sub[yr_sub["classif2.label"].astype(str).str.startswith(prefix)].copy()
    isic["sector_key"] = isic["classif2.label"].str.replace(prefix, "", regex=False)
    isic = isic[isic["sector_key"].isin(SECTOR_LABEL_MAP.keys())]
    isic = isic.sort_values("obs_value", ascending=False).head(top_n)

    result: List[Dict[str, Any]] = []
    for _, r in isic.iterrows():
        key = str(r["sector_key"])
        val = float(r["obs_value"])
        result.append(
            {
                "sector_key": key,
                "label_ko": SECTOR_LABEL_MAP.get(key, key),
                "employed_thousands": round(val, 1),
                "share_pct": round((val / total_emp) * 100.0, 1),
                "year": latest_yr,
            }
        )
    return result


def get_sector_analysis(
    sector_key: str = "I. Accommodation and food service activities",
    age_band: str = "15-29",
    sex: str = "Total",
    wh_only: bool = False,
    data_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """선택한 산업·연령대·성별 기준으로 OECD 국가별 청년 고용 비중(%) 및 3개년 증감 추이를 계산한다."""
    if sector_key not in SECTOR_LABEL_MAP:
        raise ValueError(f"지원하지 않는 산업 분류입니다: {sector_key}")
    if age_band not in ("15-29", "15-19", "20-24", "25-29"):
        raise ValueError(f"지원하지 않는 연령대입니다: {age_band}")
    if sex not in ("Total", "Male", "Female"):
        raise ValueError(f"지원하지 않는 성별입니다: {sex}")

    resolved_dir = _resolve_data_dir(data_dir)
    df = _load_sector_df_cached(os.path.join(resolved_dir, FILES["sector"]))
    code_map = _map_ilo_country_codes(data_dir)

    age_label = f"Age (Youth bands): {age_band}"
    total_label = "Economic activity (ISIC-Rev.4): Total"
    target_label = f"Economic activity (ISIC-Rev.4): {sector_key}"

    sub = df[
        (df["sex.label"] == sex)
        & (df["classif1.label"] == age_label)
        & (df["classif2.label"].isin([total_label, target_label]))
    ].dropna(subset=["time", "obs_value"])

    rows: List[Dict[str, Any]] = []
    for ref_name, grp in sub.groupby("ref_area.label"):
        c_info = code_map.get(str(ref_name))
        if not c_info:
            continue
        if wh_only and not (c_info["is_wh_target"] or c_info["is_korea"]):
            continue

        piv = grp.pivot_table(index="time", columns="classif2.label", values="obs_value", aggfunc="first")
        if total_label not in piv.columns or target_label not in piv.columns:
            continue
        piv = piv.dropna(subset=[total_label, target_label])
        piv = piv[piv[total_label] > 0]
        if piv.empty:
            continue

        piv = piv.sort_index()
        latest_yr = int(piv.index.max())
        earliest_yr = int(piv.index.min())
        latest_tot = float(piv.loc[latest_yr, total_label])
        latest_sec = float(piv.loc[latest_yr, target_label])
        share_pct = round((latest_sec / latest_tot) * 100.0, 2)

        trend_pct: Optional[float] = None
        if earliest_yr < latest_yr:
            base_sec = float(piv.loc[earliest_yr, target_label])
            if base_sec > 0:
                trend_pct = round(((latest_sec - base_sec) / base_sec) * 100.0, 1)

        rows.append(
            {
                "code": c_info["code"],
                "name_ko": c_info["name_ko"],
                "name_en": c_info["name_en"],
                "is_korea": c_info["is_korea"],
                "is_wh_target": c_info["is_wh_target"],
                "year": latest_yr,
                "base_year": earliest_yr,
                "total_employed_k": round(latest_tot, 1),
                "sector_employed_k": round(latest_sec, 1),
                "share_pct": share_pct,
                "trend_pct": trend_pct,
            }
        )

    rows.sort(key=lambda x: x["share_pct"], reverse=True)
    for idx, r in enumerate(rows, start=1):
        r["rank"] = idx

    logger.info(
        "[CALC] 산업별 청년 취업 분석 완료 (sector=%s, age=%s, sex=%s, 국가=%d개국)",
        sector_key.split(".")[0],
        age_band,
        sex,
        len(rows),
    )
    return {
        "sector_key": sector_key,
        "sector_label_ko": SECTOR_LABEL_MAP[sector_key],
        "age_band": age_band,
        "sex": sex,
        "wh_only": wh_only,
        "total": len(rows),
        "rankings": rows,
        "sector_options": SECTOR_OPTIONS,
    }


def get_country_trends(
    selected_codes: List[str],
    data_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """한국(KOR)과 선택 국가들의 2015~2025년 지표 시계열 추이를 반환한다."""
    resolved_dir = _resolve_data_dir(data_dir)
    countries = load_all_countries(data_dir)
    by_code = {c["code"]: c for c in countries}

    codes: List[str] = ["KOR"]
    for raw in selected_codes:
        c = str(raw).strip().upper()
        if c and c != "KOR" and c in by_code and c not in codes:
            codes.append(c)

    # 1. 임금 시계열
    w_df = _read_csv_readonly(os.path.join(resolved_dir, FILES["wage"]))
    w_df["TIME_PERIOD"] = pd.to_numeric(w_df["TIME_PERIOD"], errors="coerce")
    w_df["OBS_VALUE"] = pd.to_numeric(w_df["OBS_VALUE"], errors="coerce")
    w_sub = w_df[
        (w_df["REF_AREA"].isin(codes))
        & (w_df["UNIT_MEASURE"] == "USD_PPP")
        & (w_df["PAY_PERIOD"] == "A")
    ].dropna(subset=["TIME_PERIOD", "OBS_VALUE"])
    wage_piv = w_sub.pivot_table(index="REF_AREA", columns="TIME_PERIOD", values="OBS_VALUE", aggfunc="first")

    # 2. 고용/실업 시계열
    l_df = _read_csv_readonly(os.path.join(resolved_dir, FILES["labour"]))
    l_df["TIME_PERIOD"] = pd.to_numeric(l_df["TIME_PERIOD"], errors="coerce")
    l_df["OBS_VALUE"] = pd.to_numeric(l_df["OBS_VALUE"], errors="coerce")
    l_sub = l_df[(l_df["REF_AREA"].isin(codes)) & (l_df["SEX"] == "_T")].dropna(
        subset=["TIME_PERIOD", "LABOUR_FORCE_STATUS", "OBS_VALUE"]
    )
    l_piv = l_sub.pivot_table(
        index=["REF_AREA", "TIME_PERIOD"],
        columns="LABOUR_FORCE_STATUS",
        values="OBS_VALUE",
        aggfunc="first",
    )

    # 3. 임시직 시계열
    t_df = _read_csv_readonly(os.path.join(resolved_dir, FILES["temp"]))
    t_df["TIME_PERIOD"] = pd.to_numeric(t_df["TIME_PERIOD"], errors="coerce")
    t_df["OBS_VALUE"] = pd.to_numeric(t_df["OBS_VALUE"], errors="coerce")
    t_sub = t_df[t_df["REF_AREA"].isin(codes)].dropna(subset=["TIME_PERIOD", "OBS_VALUE"])
    temp_piv = t_sub.pivot_table(index="REF_AREA", columns="TIME_PERIOD", values="OBS_VALUE", aggfunc="first")

    years = list(range(2015, 2026))
    series: List[Dict[str, Any]] = []

    for code in codes:
        c_info = by_code[code]
        wage_arr: List[Optional[float]] = []
        emp_arr: List[Optional[float]] = []
        une_arr: List[Optional[float]] = []
        temp_arr: List[Optional[float]] = []

        for yr in years:
            # 임금
            if code in wage_piv.index and yr in wage_piv.columns and pd.notna(wage_piv.loc[code, yr]):
                wage_arr.append(round(float(wage_piv.loc[code, yr]), 1))
            else:
                wage_arr.append(None)

            # 고용/실업
            if (code, yr) in l_piv.index:
                row = l_piv.loc[(code, yr)]
                lf = row.get("LF")
                emp = row.get("EMP")
                une = row.get("UNE")
                if pd.notna(lf) and float(lf) > 0 and pd.notna(emp) and pd.notna(une):
                    emp_arr.append(round((float(emp) / float(lf)) * 100.0, 2))
                    une_arr.append(round((float(une) / float(lf)) * 100.0, 2))
                else:
                    emp_arr.append(None)
                    une_arr.append(None)
            else:
                emp_arr.append(None)
                une_arr.append(None)

            # 임시직
            if code in temp_piv.index and yr in temp_piv.columns and pd.notna(temp_piv.loc[code, yr]):
                temp_arr.append(round(float(temp_piv.loc[code, yr]), 2))
            else:
                temp_arr.append(None)

        series.append(
            {
                "code": code,
                "name_ko": c_info["name_ko"],
                "is_korea": code == "KOR",
                "real_wage_ppp": wage_arr,
                "employment_rate": emp_arr,
                "unemployment_rate": une_arr,
                "temp_employment_rate": temp_arr,
            }
        )

    logger.info("[CALC] 2015~2025 10년 추이 시계열 추출 완료 (국가=%s)", codes)
    return {"years": years, "series": series}


SURVEY_SECTOR_GROUPS: Dict[str, Dict[str, Any]] = {
    "hospitality": {
        "label": "카페·호텔·리테일 (워홀 인기)",
        "keys": [
            "I. Accommodation and food service activities",
            "G. Wholesale and retail trade; repair of motor vehicles and motorcycles",
        ],
    },
    "tech": {
        "label": "IT·정보통신·전문기술직",
        "keys": [
            "J. Information and communication",
            "M. Professional, scientific and technical activities",
        ],
    },
    "industry": {
        "label": "제조·건설·엔지니어링",
        "keys": [
            "C. Manufacturing",
            "F. Construction",
        ],
    },
    "agri": {
        "label": "농림어업·자연 (세컨드 비자)",
        "keys": [
            "A. Agriculture; forestry and fishing",
        ],
    },
    "any": {
        "label": "분야 상관없음 (전체 지표 기준)",
        "keys": [],
    },
}


def recommend_by_survey(
    answers: Dict[str, Any],
    top_n: int = 5,
    data_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """5단계 커리어 성향 설문 응답을 바탕으로 OECD 국가 TOP N과 실제 수치 기반 추천 이유를 반환한다."""
    goal = str(answers.get("goal", "balance"))
    sector_group = str(answers.get("sector", "any"))
    age_band = str(answers.get("age", "20-24"))
    temp_pref = str(answers.get("temp_pref", "stable"))
    scope = str(answers.get("scope", "all"))

    if age_band not in ("20-24", "25-29", "15-29"):
        age_band = "20-24"
    if sector_group not in SURVEY_SECTOR_GROUPS:
        sector_group = "any"

    goal_weights = {
        "wage": (0.20, 0.60, 0.20),
        "jobs": (0.60, 0.25, 0.15),
        "stability": (0.20, 0.20, 0.60),
        "balance": (0.35, 0.40, 0.25),
    }
    w_jobs, w_wage, w_stab = goal_weights.get(goal, (0.35, 0.40, 0.25))

    if temp_pref == "flexible":
        # 단기 알바/계약직 유연성 선호 시 임시직 패널티를 줄이고 취업 여건에 가중치 이동
        shift = w_stab * 0.6
        w_stab = round(w_stab - shift, 4)
        w_jobs = round(w_jobs + shift, 4)

    countries = load_all_countries(data_dir)
    required = ("employment_rate", "unemployment_rate", "real_wage_ppp", "temp_employment_rate")
    complete = [c for c in countries if all(c.get(k) is not None for k in required)]

    bounds = {}
    for k in required:
        vals = [float(c[k]) for c in complete]
        bounds[k] = (min(vals), max(vals))

    # 선택 산업군 비중(%) 추출 (4번째 CSV 활용)
    sector_share_map: Dict[str, float] = {}
    sector_keys = SURVEY_SECTOR_GROUPS[sector_group]["keys"]
    if sector_keys:
        resolved_dir = _resolve_data_dir(data_dir)
        sector_path = os.path.join(resolved_dir, FILES["sector"])
        if os.path.isfile(sector_path):
            df = _load_sector_df_cached(sector_path)
            code_map = _map_ilo_country_codes(data_dir)
            age_label = f"Age (Youth bands): {age_band}"
            total_label = "Economic activity (ISIC-Rev.4): Total"
            target_labels = [f"Economic activity (ISIC-Rev.4): {k}" for k in sector_keys]

            sub = df[
                (df["sex.label"] == "Total")
                & (df["classif1.label"] == age_label)
                & (df["classif2.label"].isin([total_label, *target_labels]))
            ].dropna(subset=["time", "obs_value"])

            for ref_name, grp in sub.groupby("ref_area.label"):
                c_info = code_map.get(str(ref_name))
                if not c_info:
                    continue
                piv = grp.pivot_table(index="time", columns="classif2.label", values="obs_value", aggfunc="first")
                if total_label not in piv.columns:
                    continue
                piv = piv.dropna(subset=[total_label])
                piv = piv[piv[total_label] > 0]
                if piv.empty:
                    continue
                latest_yr = int(piv.index.max())
                tot_val = float(piv.loc[latest_yr, total_label])
                sec_val = sum(
                    float(piv.loc[latest_yr, lbl])
                    for lbl in target_labels
                    if lbl in piv.columns and pd.notna(piv.loc[latest_yr, lbl])
                )
                sector_share_map[c_info["code"]] = round((sec_val / tot_val) * 100.0, 2)

    sec_vals = list(sector_share_map.values())
    sec_bounds = (min(sec_vals), max(sec_vals)) if sec_vals else (0.0, 100.0)

    scored: List[Dict[str, Any]] = []
    for c in complete:
        if scope == "wh" and not (c["is_wh_target"] or c["is_korea"]):
            continue

        emp_s = _min_max_score(float(c["employment_rate"]), *bounds["employment_rate"], reverse=False)
        une_s = _min_max_score(float(c["unemployment_rate"]), *bounds["unemployment_rate"], reverse=True)
        jobs_score = round((emp_s + une_s) / 2.0, 2)
        wage_score = round(_min_max_score(float(c["real_wage_ppp"]), *bounds["real_wage_ppp"], reverse=False), 2)
        stability_score = round(
            _min_max_score(float(c["temp_employment_rate"]), *bounds["temp_employment_rate"], reverse=True),
            2,
        )
        macro_score = w_jobs * jobs_score + w_wage * wage_score + w_stab * stability_score

        sec_share = sector_share_map.get(c["code"])
        if sector_keys and sec_share is not None and sec_vals:
            sector_score = round(_min_max_score(sec_share, sec_bounds[0], sec_bounds[1], reverse=False), 2)
            total_score = round(0.75 * macro_score + 0.25 * sector_score, 2)
        else:
            sector_score = None
            total_score = round(macro_score, 2)

        reasons: List[str] = [
            f"청년 실업률 {c['unemployment_rate']}% · 취업 비중 {c['employment_rate']}%",
            f"물가 반영 PPP 실질 최저임금 연 ${c['real_wage_ppp']:,}",
        ]
        if sec_share is not None:
            reasons.append(f"{age_band}세 '{SURVEY_SECTOR_GROUPS[sector_group]['label']}' 비중 {sec_share}%")
        else:
            reasons.append(f"청년 임시직 비중 {c['temp_employment_rate']}%")

        scored.append(
            {
                **c,
                "sector_share_pct": sec_share,
                "reasons": reasons,
                "scores": {
                    "jobs": jobs_score,
                    "wage": wage_score,
                    "stability": stability_score,
                    "sector": sector_score,
                    "total": total_score,
                },
            }
        )

    scored.sort(key=lambda x: x["scores"]["total"], reverse=True)
    for idx, item in enumerate(scored, start=1):
        item["recommend_rank"] = idx

    persona_map = {
        "wage": ("실속파 고소득 도전자", "현지 물가 대비 실질 소득을 최우선으로 극대화하는 전략가형입니다."),
        "jobs": ("기회 포착형 액션 러너", "낮은 실업률과 빠른 취업 기회를 바탕으로 빠르게 정착하는 실행형입니다."),
        "stability": ("안정 추구형 커리어 빌더", "단기직보다 정규직 비중이 높은 탄탄한 고용 환경을 선호합니다."),
        "balance": ("스마트 밸런스 탐색가", "임금·취업률·고용안정성을 고루 살피는 균형 잡힌 현실주의자입니다."),
    }
    p_title, p_desc = persona_map.get(goal, persona_map["balance"])

    top_list = scored[:top_n]
    korea_info = next((x for x in scored if x["is_korea"]), None)

    logger.info(
        "[CALC] 설문 기반 맞춤 추천 완료 (goal=%s, sector=%s, age=%s, scope=%s, 1위=%s)",
        goal,
        sector_group,
        age_band,
        scope,
        top_list[0]["code"] if top_list else "-",
    )
    return {
        "persona": {
            "title": p_title,
            "description": p_desc,
            "sector_label": SURVEY_SECTOR_GROUPS[sector_group]["label"],
            "age_band": age_band,
        },
        "evaluated_count": len(scored),
        "top_countries": top_list,
        "korea": korea_info,
    }
