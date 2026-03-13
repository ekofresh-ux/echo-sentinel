"""
ECHO — Media Sentiment Scanner
SENTINEL Ecosystem / Layer: Media Intelligence

Her sabah GitHub Actions tarafından çalıştırılır.
Anthropic API (web search tool) ile anahtar kelimeleri tarar,
sentiment skoru üretir ve data/history.json dosyasını günceller.

Gereksinimler:
    pip install anthropic python-dotenv

Ortam değişkenleri:
    ANTHROPIC_API_KEY — Anthropic API anahtarı
"""

import os
import json
import datetime
import anthropic

# ─── CONFIG ───────────────────────────────────────────────────────────────────

KEYWORDS = [
    "recession", "inflation", "war", "sanctions",
    "Fed", "rate hike", "layoffs", "default",
    "bear market", "bull market", "bearish", "bullish",
    "stagflation", "rate cut", "crash", "rally"
]

SOURCES = [
    "Bloomberg", "Financial Times", "Reuters",
    "Wall Street Journal", "The Economist", "Barron's"
]

HISTORY_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "history.json")
MAX_HISTORY_DAYS = 90  # Kaç günlük veri saklanacak

# ─── PROMPT ───────────────────────────────────────────────────────────────────

def build_prompt(keywords: list, sources: list) -> str:
    today = datetime.date.today().strftime("%d %B %Y")
    return f"""Sen bir finans medyası sentiment analistisin. Bugün {today}.

Görevin: Aşağıdaki haber kaynaklarında bugün yayınlanan haberleri analiz ederek
verilen anahtar kelimelerin frekansını ve medyanın genel tonunu ölç.

KAYNAKLAR: {", ".join(sources)}
ANAHTAR KELİMELER: {", ".join(keywords)}

Talimatlar:
1. Her kaynak için bugünkü haberleri web'de ara
2. Her anahtar kelime için son 24 saatte kaç kez ve hangi bağlamda geçtiğini değerlendir
3. Genel medya tonunu 0-100 risk skoru olarak hesapla (0=tam bullish, 100=tam bearish/riskli)
4. Sadece JSON döndür, başka hiçbir şey yazma

JSON formatı:
{{
  "date": "{datetime.date.today().isoformat()}",
  "overall_score": <0-100 integer>,
  "risk_signal": "<LOW|MEDIUM|HIGH|EXTREME>",
  "dominant_tone": "<Bear|Neutral|Bull>",
  "bear_pct": <0-100 integer>,
  "neutral_pct": <0-100 integer>,
  "bull_pct": <0-100 integer>,
  "keyword_scores": [
    {{
      "keyword": "<string>",
      "frequency_estimate": "<LOW|MED|HIGH|VERY_HIGH>",
      "sentiment": "<negative|neutral|positive>",
      "score": <0-100 integer>
    }}
  ],
  "sources": [
    {{
      "name": "<source name>",
      "bear": <0-100 integer>,
      "neutral": <0-100 integer>,
      "bull": <0-100 integer>
    }}
  ],
  "source_summary": "<3-4 cümle türkçe özet: bugün hangi temalar dominant, genel medya tonu>",
  "sentinel_signal": "<SENTINEL sistemi için 1-2 cümle türkçe macro risk özeti>"
}}"""

# ─── API CALL ─────────────────────────────────────────────────────────────────

def run_scan() -> dict:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    response = client.messages.create(
        model="claude-opus-4-5-20251101",
        max_tokens=2000,
        tools=[{"type": "web_search_20250305", "name": "web_search"}],
        messages=[{"role": "user", "content": build_prompt(KEYWORDS, SOURCES)}]
    )

    # Content bloklarından JSON'u çıkar
    raw = ""
    for block in response.content:
        if block.type == "text":
            raw += block.text

    # JSON parse
    clean = raw.strip()
    if clean.startswith("```"):
        clean = clean.split("```")[1]
        if clean.startswith("json"):
            clean = clean[4:]
    clean = clean.strip()

    return json.loads(clean)

# ─── HISTORY ──────────────────────────────────────────────────────────────────

def load_history() -> list:
    if not os.path.exists(HISTORY_FILE):
        return []
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_history(history: list):
    os.makedirs(os.path.dirname(HISTORY_FILE), exist_ok=True)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)

def update_history(new_result: dict):
    history = load_history()
    today_str = datetime.date.today().isoformat()

    # Bugün zaten varsa güncelle, yoksa başa ekle
    history = [h for h in history if h.get("date") != today_str]
    history.insert(0, new_result)

    # MAX_HISTORY_DAYS'ten eski kayıtları sil
    history = history[:MAX_HISTORY_DAYS]

    save_history(history)
    print(f"[ECHO] History updated: {len(history)} records")

# ─── DASHBOARD DATA ───────────────────────────────────────────────────────────

def update_dashboard_data(result: dict, history: list):
    """
    Dashboard HTML'inin okuyacağı data.json dosyasını günceller.
    """
    data_path = os.path.join(os.path.dirname(HISTORY_FILE), "data.json")
    payload = {
        "today": result,
        "history": history[:14],  # Son 14 gün trend için
        "generated_at": datetime.datetime.utcnow().isoformat() + "Z"
    }
    with open(data_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"[ECHO] data.json updated")

# ─── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    print(f"[ECHO] Scan starting — {datetime.date.today()}")
    print(f"[ECHO] Keywords: {len(KEYWORDS)} | Sources: {len(SOURCES)}")

    try:
        result = run_scan()
        print(f"[ECHO] Score: {result['overall_score']} | Signal: {result['risk_signal']} | Tone: {result['dominant_tone']}")
    except Exception as e:
        print(f"[ECHO] API error: {e}")
        raise

    update_history(result)
    history = load_history()
    update_dashboard_data(result, history)

    print(f"[ECHO] Scan complete ✓")
    return result

if __name__ == "__main__":
    main()
