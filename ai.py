import requests

GEMINI_API_KEY = "AQ.Ab8RN6JCQdFwGhtZJH0m4wiTAhiCnnRmR2MphfXnh2pJ642C7A"

def ask_ai(prompt_text: str) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI_API_KEY}"
    try:
        r = requests.post(url, json={"contents": [{"parts": [{"text": prompt_text}]}]}, timeout=45)
        d = r.json()
        if r.status_code != 200:
            return f"خطأ AI: {d.get('error', {}).get('message', r.text)}"
        c = d.get("candidates", [])
        p = c[0].get("content", {}).get("parts", []) if c else []
        return "".join(x.get("text", "") for x in p).strip() or "لم يتم إرجاع رد."
    except Exception as e:
        return f"خطأ اتصال: {e}"
