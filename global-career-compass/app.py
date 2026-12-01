from collections import deque
import logging
import os
import traceback
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

from data_loader import (
    check_data_files,
    compare_with_korea,
    get_country_raw_evidence,
    get_country_trends,
    get_rankings,
    get_sector_analysis,
    load_all_countries,
    recommend_by_survey,
    recommend_countries,
)

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


class MemoryLogHandler(logging.Handler):
    """백엔드 데이터 탐색·계산 로그를 화면에서 조회할 수 있도록 메모리에 보관한다."""

    def __init__(self, maxlen: int = 200):
        super().__init__()
        self.records: deque = deque(maxlen=maxlen)
        self.seq = 0

    def emit(self, record: logging.LogRecord) -> None:
        msg = self.format(record)
        # /api/logs 폴링 자체 로그는 노이즈 방지를 위해 제외
        if "/api/logs" in msg:
            return
        self.seq += 1
        self.records.append(
            {
                "seq": self.seq,
                "level": record.levelname,
                "message": msg,
            }
        )


memory_log_handler = MemoryLogHandler(maxlen=250)
memory_log_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
logging.getLogger().addHandler(memory_log_handler)

app = Flask(__name__)
app.config["JSON_AS_ASCII"] = False


def _get_countries_cached():
    """원자료를 읽기 전용으로 로드한다."""
    return load_all_countries(os.getenv("DATA_DIR", "data"))


@app.route("/")
def index():
    logger.info("[REQUEST] GET /")
    return render_template("index.html")


@app.route("/data-test")
def data_test_page():
    logger.info("[REQUEST] GET /data-test")
    return render_template("test_data.html")


@app.route("/health")
def health():
    logger.info("[REQUEST] GET /health")
    try:
        file_status = check_data_files(os.getenv("DATA_DIR", "data"))
        all_ok = all(info["exists"] for info in file_status["files"].values())
        countries = _get_countries_cached() if all_ok else []
        payload = {
            "status": "ok" if all_ok else "degraded",
            "country_count": len(countries),
            "data_files": file_status,
        }
        logger.info("[RESPONSE] GET /health status=200 (countries=%d)", len(countries))
        return jsonify(payload), 200
    except Exception as exc:
        logger.error("[ERROR] GET /health 실패: %s\n%s", exc, traceback.format_exc())
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/countries")
def api_countries():
    logger.info("[REQUEST] GET /api/countries")
    try:
        countries = _get_countries_cached()
        payload = {
            "total": len(countries),
            "countries": countries,
        }
        logger.info("[RESPONSE] GET /api/countries status=200 (total=%d)", len(countries))
        return jsonify(payload), 200
    except Exception as exc:
        logger.error("[ERROR] GET /api/countries 실패: %s\n%s", exc, traceback.format_exc())
        return jsonify({"error": str(exc)}), 500


@app.route("/api/compare", methods=["POST"])
def api_compare():
    body = request.get_json(silent=True) or {}
    codes = body.get("codes", [])
    logger.info("[REQUEST] POST /api/compare codes=%s", codes)

    if not isinstance(codes, list):
        return jsonify({"error": "'codes'는 국가 코드 배열이어야 합니다."}), 400

    try:
        result = compare_with_korea(codes, os.getenv("DATA_DIR", "data"))
        logger.info(
            "[RESPONSE] POST /api/compare status=200 (count=%d)",
            len(result["comparisons"]),
        )
        return jsonify(result), 200
    except Exception as exc:
        logger.error("[ERROR] POST /api/compare 실패: %s\n%s", exc, traceback.format_exc())
        return jsonify({"error": str(exc)}), 500


@app.route("/api/rankings")
def api_rankings():
    metric = request.args.get("metric", "real_wage_ppp")
    wh_only = request.args.get("wh_only", "false").lower() == "true"
    complete_only = request.args.get("complete_only", "false").lower() == "true"
    logger.info(
        "[REQUEST] GET /api/rankings metric=%s wh_only=%s complete_only=%s",
        metric,
        wh_only,
        complete_only,
    )

    try:
        result = get_rankings(
            metric=metric,
            wh_only=wh_only,
            complete_only=complete_only,
            data_dir=os.getenv("DATA_DIR", "data"),
        )
        logger.info(
            "[RESPONSE] GET /api/rankings status=200 (metric=%s, total=%d)",
            metric,
            result["total"],
        )
        return jsonify(result), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        logger.error("[ERROR] GET /api/rankings 실패: %s\n%s", exc, traceback.format_exc())
        return jsonify({"error": str(exc)}), 500


@app.route("/api/recommend", methods=["POST"])
def api_recommend():
    body = request.get_json(silent=True) or {}
    weights = body.get("weights", {"jobs": 40, "wage": 40, "stability": 20})
    logger.info("[REQUEST] POST /api/recommend weights=%s", weights)

    if not isinstance(weights, dict):
        return jsonify({"error": "'weights'는 객체 형태여야 합니다."}), 400

    try:
        result = recommend_countries(weights=weights, top_n=5, data_dir=os.getenv("DATA_DIR", "data"))
        logger.info(
            "[RESPONSE] POST /api/recommend status=200 (top1=%s)",
            result["top_countries"][0]["code"] if result["top_countries"] else "-",
        )
        return jsonify(result), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        logger.error("[ERROR] POST /api/recommend 실패: %s\n%s", exc, traceback.format_exc())
        return jsonify({"error": str(exc)}), 500


@app.route("/api/logs")
def api_logs():
    since = request.args.get("since", default=0, type=int)
    items = [r for r in memory_log_handler.records if r["seq"] > since]
    return jsonify({"latest_seq": memory_log_handler.seq, "logs": items}), 200


@app.route("/api/raw-evidence/<code>")
def api_raw_evidence(code: str):
    logger.info("[REQUEST] GET /api/raw-evidence/%s", code)
    try:
        data = get_country_raw_evidence(code, os.getenv("DATA_DIR", "data"))
        logger.info("[RESPONSE] GET /api/raw-evidence/%s status=200", code)
        return jsonify(data), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404
    except Exception as exc:
        logger.error("[ERROR] GET /api/raw-evidence/%s 실패: %s\n%s", code, exc, traceback.format_exc())
        return jsonify({"error": str(exc)}), 500


@app.route("/api/sectors")
def api_sectors():
    sector = request.args.get("sector", "I. Accommodation and food service activities")
    age = request.args.get("age", "15-29")
    sex = request.args.get("sex", "Total")
    wh_only = request.args.get("wh_only", "false").lower() == "true"
    logger.info("[REQUEST] GET /api/sectors sector=%s age=%s sex=%s wh_only=%s", sector, age, sex, wh_only)

    try:
        result = get_sector_analysis(
            sector_key=sector,
            age_band=age,
            sex=sex,
            wh_only=wh_only,
            data_dir=os.getenv("DATA_DIR", "data"),
        )
        logger.info("[RESPONSE] GET /api/sectors status=200 (total=%d)", result["total"])
        return jsonify(result), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        logger.error("[ERROR] GET /api/sectors 실패: %s\n%s", exc, traceback.format_exc())
        return jsonify({"error": str(exc)}), 500


@app.route("/api/trends", methods=["POST"])
def api_trends():
    body = request.get_json(silent=True) or {}
    codes = body.get("codes", [])
    logger.info("[REQUEST] POST /api/trends codes=%s", codes)

    if not isinstance(codes, list):
        return jsonify({"error": "'codes'는 국가 코드 배열이어야 합니다."}), 400

    try:
        result = get_country_trends(codes, os.getenv("DATA_DIR", "data"))
        logger.info("[RESPONSE] POST /api/trends status=200 (series=%d)", len(result["series"]))
        return jsonify(result), 200
    except Exception as exc:
        logger.error("[ERROR] POST /api/trends 실패: %s\n%s", exc, traceback.format_exc())
        return jsonify({"error": str(exc)}), 500


@app.route("/api/recommend-survey", methods=["POST"])
def api_recommend_survey():
    body = request.get_json(silent=True) or {}
    answers = body.get("answers", {})
    logger.info("[REQUEST] POST /api/recommend-survey answers=%s", answers)

    if not isinstance(answers, dict):
        return jsonify({"error": "'answers'는 객체 형태여야 합니다."}), 400

    try:
        result = recommend_by_survey(answers=answers, top_n=5, data_dir=os.getenv("DATA_DIR", "data"))
        logger.info(
            "[RESPONSE] POST /api/recommend-survey status=200 (top1=%s)",
            result["top_countries"][0]["code"] if result["top_countries"] else "-",
        )
        return jsonify(result), 200
    except Exception as exc:
        logger.error("[ERROR] POST /api/recommend-survey 실패: %s\n%s", exc, traceback.format_exc())
        return jsonify({"error": str(exc)}), 500


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "true").lower() == "true"
    app.run(host="127.0.0.1", port=port, debug=debug)
