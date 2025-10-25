from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import requests
import edge_tts
import asyncio
import os
import uuid
from datetime import datetime

app = Flask(__name__)
CORS(app)

# Настройки
CHATBASE_API_URL = "https://www.chatbase.co/api/v1/chat"
CHATBASE_API_KEY = os.environ.get('CHATBASE_API_KEY', '')
CHATBASE_CHATBOT_ID = os.environ.get('CHATBASE_CHATBOT_ID', '')

# Папка для временных аудио файлов
AUDIO_DIR = '/tmp/audio'
os.makedirs(AUDIO_DIR, exist_ok=True)

@app.route('/api/chat', methods=['POST'])
def chat():
    """Проксирование запросов к Chatbase"""
    try:
        data = request.json
        
        headers = {
            'Authorization': f'Bearer {CHATBASE_API_KEY}',
            'Content-Type': 'application/json'
        }
        
        payload = {
            'messages': data.get('messages', []),
            'chatbotId': CHATBASE_CHATBOT_ID,
            'stream': False
        }
        
        response = requests.post(CHATBASE_API_URL, json=payload, headers=headers)
        response.raise_for_status()
        
        return jsonify(response.json())
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/tts', methods=['POST'])
def text_to_speech():
    """Преобразование текста в речь через Edge TTS"""
    try:
        data = request.json
        text = data.get('text', '')
        
        if not text:
            return jsonify({'error': 'Text is required'}), 400
        
        # Генерация уникального имени файла
        audio_id = str(uuid.uuid4())
        audio_path = os.path.join(AUDIO_DIR, f'{audio_id}.mp3')
        
        # Асинхронная генерация аудио
        asyncio.run(generate_audio(text, audio_path))
        
        # Отправка файла клиенту
        return send_file(
            audio_path,
            mimetype='audio/mpeg',
            as_attachment=False,
            download_name='speech.mp3'
        )
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


async def generate_audio(text, output_path):
    """Генерация аудио с помощью Edge TTS"""
    # Голоса для русского языка:
    # ru-RU-DmitryNeural (мужской)
    # ru-RU-SvetlanaNeural (женский)
    
    # Для казахского языка:
    # kk-KZ-AigulNeural (женский)
    # kk-KZ-DauletNeural (мужской)
    
    voice = "ru-RU-SvetlanaNeural"  # Женский голос
    
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(output_path)


@app.route('/api/voices', methods=['GET'])
async def get_voices():
    """Получение списка доступных голосов"""
    try:
        voices = await edge_tts.list_voices()
        
        # Фильтруем только русские и казахские голоса
        filtered_voices = [
            {
                'name': v['ShortName'],
                'gender': v['Gender'],
                'locale': v['Locale']
            }
            for v in voices
            if v['Locale'].startswith('ru-') or v['Locale'].startswith('kk-')
        ]
        
        return jsonify({'voices': filtered_voices})
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/health', methods=['GET'])
def health():
    """Проверка работоспособности сервера"""
    return jsonify({'status': 'ok', 'timestamp': datetime.now().isoformat()})


# Очистка старых аудио файлов (запускается периодически)
def cleanup_old_audio_files():
    """Удаление аудио файлов старше 1 часа"""
    try:
        current_time = datetime.now().timestamp()
        for filename in os.listdir(AUDIO_DIR):
            file_path = os.path.join(AUDIO_DIR, filename)
            file_age = current_time - os.path.getmtime(file_path)
            
            # Удалить файлы старше 1 часа (3600 секунд)
            if file_age > 3600:
                os.remove(file_path)
    except Exception as e:
        print(f"Cleanup error: {e}")


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
