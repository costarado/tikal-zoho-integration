"""
Веб-сервис для создания звонков из Zoho CRM через Tikal API
Используется для интеграции с Zoho Workflow/Deluge
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import hmac
import os
import sys
import io
import logging

if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

try:
    from tikal_client.tikal_client_v2 import TikalClientV2
    from config import TIKAL_CONFIG
except ImportError as e:
    print(f"❌ Ошибка импорта: {e}")
    sys.exit(1)

app = Flask(__name__)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

CALL_API_SECRET = os.environ.get("CALL_API_SECRET", "").strip()
CORS_ALLOWED_ORIGINS = os.environ.get("CORS_ALLOWED_ORIGINS", "").strip()
ZOHO_CORS_ORIGINS = [
    "https://crm.zoho.com",
    "https://crm.zoho.eu",
    "https://crm.zoho.in",
    "https://crm.zoho.com.au",
    "https://crm.zoho.jp",
    "https://crm.zoho.uk",
    "https://crm.zoho.sa",
    "https://crm.zohocloud.ca",
    "https://crm.zoho.com.cn",
]


def _configure_cors(flask_app):
    if not CORS_ALLOWED_ORIGINS or CORS_ALLOWED_ORIGINS == "*":
        CORS(flask_app)
        return
    if CORS_ALLOWED_ORIGINS.lower() == "zoho":
        CORS(flask_app, origins=ZOHO_CORS_ORIGINS)
        return
    origins = [origin.strip() for origin in CORS_ALLOWED_ORIGINS.split(",") if origin.strip()]
    CORS(flask_app, origins=origins or ZOHO_CORS_ORIGINS)


def _secrets_match(provided, expected):
    if not provided or not expected:
        return False
    provided_bytes = provided.encode("utf-8")
    expected_bytes = expected.encode("utf-8")
    if len(provided_bytes) != len(expected_bytes):
        return False
    return hmac.compare_digest(provided_bytes, expected_bytes)


def _extract_request_secret():
    header_key = (request.headers.get("X-API-Key") or "").strip()
    if header_key:
        return header_key
    auth_header = (request.headers.get("Authorization") or "").strip()
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return ""


def require_call_api_auth():
    if not CALL_API_SECRET:
        return None
    if _secrets_match(_extract_request_secret(), CALL_API_SECRET):
        return None
    return jsonify({"success": False, "error": "Unauthorized"}), 401


_configure_cors(app)


def create_tikal_client():
    """Создает клиент Tikal API"""
    return TikalClientV2(
        base_url=TIKAL_CONFIG['base_url'],
        api_key=TIKAL_CONFIG['api_key'],
        format=TIKAL_CONFIG.get('format', 'json')
    )


@app.route('/health', methods=['GET'])
def health():
    """Проверка работоспособности сервиса"""
    return jsonify({
        'status': 'ok',
        'service': 'Zoho Call Service',
        'tikal_api': TIKAL_CONFIG['base_url']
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
        
        # Дополнительные параметры
        custom1 = data.get('custom1', '')
        custom2 = data.get('custom2', '')
        zoho_contact_id = data.get('zoho_contact_id', '')
        
        # Создаем клиент и звонок
        client = create_tikal_client()
        
        logger.info(f"Creating call: agent_id={agent_id}, phone={phone_number}")
        
        result = client.calls.originate(
            agent_id=agent_id,
            dest_num=phone_number,
            custom1=custom1 or zoho_contact_id,
            custom2=custom2
        )
        
        client.close()
        
        # Проверяем результат
        if result.get('data', {}).get('status', {}).get('code') == '200':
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
        client = create_tikal_client()
        # Простая проверка подключения
        client.close()
        
        return jsonify({
            'status': 'ok',
            'tikal_api': TIKAL_CONFIG['base_url'],
            'service': 'Zoho Call Service'
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500


if __name__ == '__main__':
    print("=" * 70)
    print("📞 Zoho Call Service - Веб-сервис для создания звонков")
    print("=" * 70)
    print(f"\n🌐 Сервис запущен на: http://localhost:5000")
    print(f"📋 Endpoints:")
    print(f"   GET  /health - проверка работоспособности")
    print(f"   POST /api/call/create - создание звонка")
    print(f"   GET  /api/call/status - статус сервиса")
    print(f"\n💡 Используйте этот сервис для интеграции с Zoho CRM")
    print(f"   См. инструкцию: ZOHO_CALL_INTEGRATION.md")
    print("=" * 70)
    print()
    
    # Запуск сервера
    app.run(host='0.0.0.0', port=5000, debug=False)
