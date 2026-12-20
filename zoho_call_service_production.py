"""
Веб-сервис для создания звонков из Zoho CRM через Tikal API
Версия для Production развертывания (Railway, Render, и т.д.)
Standalone версия без зависимостей от tikal_client
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import hmac
import os
import requests
import logging

app = Flask(__name__)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Конфигурация из переменных окружения (для production)
TIKAL_BASE_URL = os.environ.get('TIKAL_BASE_URL', 'http://arielsip.com')
TIKAL_API_KEY = os.environ.get('TIKAL_API_KEY')
TIKAL_FORMAT = os.environ.get('TIKAL_FORMAT', 'json')
CALL_API_SECRET = os.environ.get('CALL_API_SECRET', '').strip()
CORS_ALLOWED_ORIGINS = os.environ.get('CORS_ALLOWED_ORIGINS', '').strip()

ZOHO_CORS_ORIGINS = [
    'https://crm.zoho.com',
    'https://crm.zoho.eu',
    'https://crm.zoho.in',
    'https://crm.zoho.com.au',
    'https://crm.zoho.jp',
    'https://crm.zoho.uk',
    'https://crm.zoho.sa',
    'https://crm.zohocloud.ca',
    'https://crm.zoho.com.cn',
]


def _configure_cors(flask_app):
    """Keep wildcard CORS unless CORS_ALLOWED_ORIGINS is set."""
    if not CORS_ALLOWED_ORIGINS or CORS_ALLOWED_ORIGINS == '*':
        CORS(flask_app)
        return
    if CORS_ALLOWED_ORIGINS.lower() == 'zoho':
        CORS(flask_app, origins=ZOHO_CORS_ORIGINS)
        return
    origins = [origin.strip() for origin in CORS_ALLOWED_ORIGINS.split(',') if origin.strip()]
    CORS(flask_app, origins=origins or ZOHO_CORS_ORIGINS)


def _secrets_match(provided, expected):
    if not provided or not expected:
        return False
    provided_bytes = provided.encode('utf-8')
    expected_bytes = expected.encode('utf-8')
    if len(provided_bytes) != len(expected_bytes):
        return False
    return hmac.compare_digest(provided_bytes, expected_bytes)


def _extract_request_secret():
    header_key = (request.headers.get('X-API-Key') or '').strip()
    if header_key:
        return header_key
    auth_header = (request.headers.get('Authorization') or '').strip()
    if auth_header.lower().startswith('bearer '):
        return auth_header[7:].strip()
    return ''


def require_call_api_auth():
    """If CALL_API_SECRET is unset, keep the previous unauthenticated behavior."""
    if not CALL_API_SECRET:
        return None
    if _secrets_match(_extract_request_secret(), CALL_API_SECRET):
        return None
    return jsonify({
        'success': False,
        'error': 'Unauthorized'
    }), 401


def require_tikal_api_key():
    if TIKAL_API_KEY:
        return TIKAL_API_KEY
    raise RuntimeError('TIKAL_API_KEY environment variable is required')


_configure_cors(app)

if not TIKAL_API_KEY:
    raise RuntimeError('TIKAL_API_KEY environment variable is required')


def call_tikal_api(endpoint, params):
    """
    Вызывает Tikal API endpoint
    
    Args:
        endpoint: Путь к API endpoint (например, '/api/call/originate')
        params: Словарь с параметрами запроса
    
    Returns:
        dict: Ответ от API
    """
    url = f"{TIKAL_BASE_URL}{endpoint}"
    
    # Добавляем обязательные параметры
    params['api_key'] = require_tikal_api_key()
    params['format'] = TIKAL_FORMAT
    
    try:
        response = requests.post(url, data=params, timeout=30)
        response.raise_for_status()
        
        if TIKAL_FORMAT == 'json':
            return response.json()
        else:
            return {'data': response.text}
    
    except requests.exceptions.RequestException as e:
        logger.error(f"Tikal API error: {e}")
        return {
            'data': {
                'status': {
                    'code': '500',
                    'message': str(e)
                }
            }
        }


@app.route('/health', methods=['GET'])
def health():
    """Проверка работоспособности сервиса"""
    return jsonify({
        'status': 'ok',
        'service': 'Zoho Call Service',
        'tikal_api': TIKAL_BASE_URL,
        'environment': os.environ.get('ENVIRONMENT', 'production')
    })


@app.route('/api/call/create', methods=['POST'])
def create_call():
    """
    Создает звонок через Tikal API
    
    Параметры запроса (JSON):
    - agent_id: ID агента (обязательно)
    - phone_number: Номер телефона (обязательно)
    - custom1: Пользовательское поле 1 (опционально)
    - custom2: Пользовательское поле 2 (опционально)
    - zoho_contact_id: ID контакта в Zoho (опционально, для логирования)
    
    Пример запроса:
    {
        "agent_id": "6701",
        "phone_number": "0508155492",
        "custom1": "zoho_contact_123",
        "custom2": "campaign_456"
    }
    """
    auth_error = require_call_api_auth()
    if auth_error:
        return auth_error

    try:
        if not TIKAL_API_KEY:
            return jsonify({
                'success': False,
                'error': 'TIKAL_API_KEY environment variable is required'
            }), 500

        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No JSON data provided'
            }), 400
        
        # Проверка обязательных полей
        agent_id = data.get('agent_id')
        phone_number = data.get('phone_number') or data.get('dest_num')
        
        if not agent_id:
            return jsonify({
                'success': False,
                'error': 'agent_id is required'
            }), 400
        
        if not phone_number:
            return jsonify({
                'success': False,
                'error': 'phone_number is required'
            }), 400
        
        # Очистка номера телефона (только цифры)
        phone_number = ''.join(filter(str.isdigit, str(phone_number)))
        
        # Дополнительные параметры
        custom1 = data.get('custom1', '')
        custom2 = data.get('custom2', '')
        zoho_contact_id = data.get('zoho_contact_id', '')
        
        # Подготовка параметров для Tikal API
        tikal_params = {
            'ag_exten': str(agent_id),  # Agent extension (login)
            'dest_num': phone_number,   # Destination number (only digits)
        }
        
        # Добавляем custom поля, если есть
        if custom1 or zoho_contact_id:
            tikal_params['custom1'] = custom1 or zoho_contact_id
        if custom2:
            tikal_params['custom2'] = custom2
        
        logger.info(f"Creating call: agent_id={agent_id}, phone={phone_number}")
        
        # Вызов Tikal API
        result = call_tikal_api('/api/call/originate', tikal_params)
        
        # Проверяем результат
        status_code = result.get('data', {}).get('status', {}).get('code', '')
        
        if status_code == '200':
            return jsonify({
                'success': True,
                'message': 'Call created successfully',
                'data': result.get('data', {}),
                'agent_id': agent_id,
                'phone_number': phone_number
            }), 200
        else:
            error_msg = result.get('data', {}).get('status', {}).get('message', 'Unknown error')
            return jsonify({
                'success': False,
                'error': error_msg,
                'data': result
            }), 400
    
    except Exception as e:
        logger.error(f"Error creating call: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/call/status', methods=['GET'])
def call_status():
    """Проверка статуса сервиса"""
    try:
        if not TIKAL_API_KEY:
            return jsonify({
                'status': 'error',
                'error': 'TIKAL_API_KEY environment variable is required'
            }), 500

        # Простая проверка подключения к Tikal API
        test_params = {'format': TIKAL_FORMAT}
        result = call_tikal_api('/api/call/get_incoming', test_params)
        
        return jsonify({
            'status': 'ok',
            'tikal_api': TIKAL_BASE_URL,
            'service': 'Zoho Call Service',
            'environment': os.environ.get('ENVIRONMENT', 'production')
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500


if __name__ == '__main__':
    # Получаем порт из переменной окружения (для Railway, Render и т.д.)
    port = int(os.environ.get('PORT', 5000))
    
    print("=" * 70)
    print("📞 Zoho Call Service - Production Version")
    print("=" * 70)
    print(f"\n🌐 Сервис запущен на порту: {port}")
    print(f"📋 Endpoints:")
    print(f"   GET  /health - проверка работоспособности")
    print(f"   POST /api/call/create - создание звонка")
    print(f"   GET  /api/call/status - статус сервиса")
    print(f"\n💡 Используйте этот сервис для интеграции с Zoho CRM")
    print("=" * 70)
    print()
    
    # Запуск сервера
    app.run(host='0.0.0.0', port=port, debug=False)
