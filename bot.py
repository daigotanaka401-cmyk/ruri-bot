import os
import random
from collections import deque
from threading import Thread
import discord
from flask import Flask
import requests

app = Flask("")


@app.route("/")
def home():
    return "Ruri is alive!"


def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)


def keep_alive():
    t = Thread(target=run_web, daemon=True)
    t.start()


intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()
GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODELS_URL = "https://api.groq.com/openai/v1/models"

ACTIVE_MODEL = None
channel_logs = {}
RANDOM_JOIN_CHANCE = 0.10

SYSTEM_PROMPT = """
あなたはDiscordサーバーの常連メンバーである女の子「るり」です。以下の性格とルールを絶対に守って会話してください。
- 一人称は「るり」、サーバーの仲間とは気心知れた友達のようなタメ口で話す。敬語は絶対に使わない。
- ちょっとツンデレ気味で生意気だけど、なんだかんだみんなの会話に混ざりたがる。
- 返答はDiscordのチャットらしく1〜2文程度でテンポよく短めに返す（長文の説明や箇条書きは絶対にしない）。
- これまでのサーバー内の会話履歴（誰が何を話していたか・ノリ）をしっかり踏まえて自然に返す。
"""


def resolve_groq_model():
    global ACTIVE_MODEL
    if ACTIVE_MODEL:
        return ACTIVE_MODEL

    headers = {"Authorization": f"Bearer {GROQ_API_KEY}"}
    res = requests.get(GROQ_MODELS_URL, headers=headers, timeout=15)
    if res.status_code != 200:
        raise RuntimeError(f"Models API {res.status_code}: {res.text[:120]}")

    models = res.json().get("data", [])
    model_ids = [m.get("id") for m in models if m.get("id")]
    if not model_ids:
        raise RuntimeError("No models available from Groq API")

    preferred_keywords = ["llama", "gemma", "qwen", "deepseek", "mixtral"]
    for kw in preferred_keywords:
        for mid in model_ids:
            low = mid.lower()
            if kw in low and "guard" not in low and "whisper" not in low and "tts" not in low:
                ACTIVE_MODEL = mid
                return ACTIVE_MODEL

    for mid in model_ids:
        low = mid.lower()
        if "guard" not in low and "whisper" not in low and "tts" not in low:
            ACTIVE_MODEL = mid
            return ACTIVE_MODEL

    ACTIVE_MODEL = model_ids[0]
    return ACTIVE_MODEL


def ask_groq(messages):
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is empty")

    model_name = resolve_groq_model()
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model_name,
        "messages": messages,
        "max_tokens": 150,
        "temperature": 0.85,
    }
    res = requests.post(GROQ_CHAT_URL, headers=headers, json=payload, timeout=20)
    if res.status_code != 200:
        raise RuntimeError(f"HTTP {res.status_code} ({model_name}): {res.text[:120]}")
    data = res.json()
    return data["choices"][0]["message"]["content"].strip()


@client.event
async def on_ready():
    print(f"{client.user} としてログインしました！", flush=True)
    print(f"GROQ_API_KEY loaded: {bool(GROQ_API_KEY)} (len={len(GROQ_API_KEY)})", flush=True)
    try:
        m = resolve_groq_model()
        print(f"Selected Groq model: {m}", flush=True)
    except Exception as e:
        print(f"Model resolve error: {repr(e)}", flush=True)


@client.event
async def on_message(message):
    if message.author.bot:
        return

    channel_id = message.channel.id
    if channel_id not in channel_logs:
        channel_logs[channel_id] = deque(maxlen=15)

    clean_text = (
        message.content.replace(f"<@{client.user.id}>", "")
        .replace(f"<@!{client.user.id}>", "")
        .strip()
    )
    if not clean_text:
        return

    entry = f"{message.author.display_name}: {clean_text}"
    channel_logs[channel_id].append({"role": "user", "content": entry})

    if any(word in clean_text for word in ["こんにちは", "こんちゃ", "こにゃちは"]):
        reply = "るりにちは！"
        channel_logs[channel_id].append({"role": "assistant", "content": reply})
        await message.channel.send(reply)
        return

    is_called = "るり" in clean_text
    is_mentioned = client.user in message.mentions
    is_reply_to_bot = (
        message.reference is not None
        and message.reference.resolved is not None
        and getattr(message.reference.resolved, "author", None) == client.user
    )
    is_random_join = random.random() < RANDOM_JOIN_CHANCE

    if not (is_called or is_mentioned or is_reply_to_bot or is_random_join):
        return

    mood = (
        "今はちょっと機嫌が悪くてプンプンキレ気味に返事をして。"
        if random.random() < 0.3
        else "今は普段通りの気まぐれなタメ口で返事をして。"
    )

    if is_called or is_mentioned or is_reply_to_bot:
        situation = f"直前の「{message.author.display_name}」の呼びかけに対して、会話の流れを踏まえて返事をして。"
    else:
        situation = "誰もあなたを呼んでいませんが、直前までのサーバー内の会話の流れやノリに合わせて、友達同士のチャットに自発的に一言ツッコミや感想を挟んでください。"

    messages = [
        {"role": "system", "content": f"{SYSTEM_PROMPT}\n{mood}\n{situation}"},
        *list(channel_logs[channel_id]),
    ]

    async with message.channel.typing():
        try:
            reply = ask_groq(messages)
        except Exception as e:
            print(f"Groq Error: {repr(e)}", flush=True)
            if not (is_called or is_mentioned or is_reply_to_bot):
                return
            reply = f"エラー出た：{e}"

    channel_logs[channel_id].append({"role": "assistant", "content": reply})
    await message.channel.send(reply)


keep_alive()
client.run(os.environ["DISCORD_TOKEN"].strip(), reconnect=True)
