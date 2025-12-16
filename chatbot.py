import os
import time
from flask import Flask, request, abort
from linebot import LineBotApi, WebhookHandler
from linebot.exceptions import InvalidSignatureError
from linebot.models import MessageEvent, TextMessage, TextSendMessage
from dotenv import load_dotenv
import google.generativeai as genai

load_dotenv()

# --- 設定 ---
CHANNEL_ACCESS_TOKEN = os.getenv('LINE_CHANNEL_ACCESS_TOKEN')
CHANNEL_SECRET = os.getenv('LINE_CHANNEL_SECRET')
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')

# 初始化 Gemini
genai.configure(api_key=GEMINI_API_KEY)
# 使用更穩定的名稱宣告方式
model = genai.GenerativeModel('gemini-2.5-flash')

app = Flask(__name__)

# 修正：增加 timeout 設定防止 ReadTimeout
line_bot_api = LineBotApi(CHANNEL_ACCESS_TOKEN, timeout=20) 
handler = WebhookHandler(CHANNEL_SECRET)

def get_gemini_response(user_message):
    try:
        # 設定安全性過濾 (可選，防止模型因內容被阻擋而回傳空值)
        generation_config = {
            "temperature": 0.7,
            "top_p": 0.95,
            "top_k": 40,
            "max_output_tokens": 1000,
        }
        
        response = model.generate_content(user_message, generation_config=generation_config)
        
        if response.text:
            return response.text
        return "Gemini 沒能給出答案..."

    except Exception as e:
        error_msg = str(e)
        if "429" in error_msg:
            return "目前詢問人數過多，請稍等一分鐘再試試看喔！"
        print(f"Gemini 錯誤: {e}")
        return "模型服務目前有點忙碌，請稍後再試。"

@app.route("/callback", methods=['POST'])
def callback():
    signature = request.headers.get('X-Line-Signature')
    body = request.get_data(as_text=True)
    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        abort(400)
    return 'OK'

@handler.add(MessageEvent, message=TextMessage)
def handle_message(event):
    user_text = event.message.text
    
    # 取得 Gemini 回覆
    gemini_reply = get_gemini_response(user_text)
    
    try:
        # 回傳給 LINE
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text=gemini_reply)
        )
    except Exception as e:
        print(f"LINE 回傳錯誤: {e}")

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000)