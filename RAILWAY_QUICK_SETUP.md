# ⚡ Быстрая настройка Railway

## 🎯 Ваша страница настроек

Откройте эту страницу:
```
https://railway.com/project/d13ce5e2-287b-4f07-9803-a4a001af2b4a/service/9e82976c-f666-4415-bf7c-d72562425136/settings
```

---

## 📝 Шаг 1: Добавьте переменные окружения

1. На странице настроек найдите раздел **"Variables"**
2. Нажмите **"New Variable"**
3. Добавьте по очереди:

### Переменная 1:
- **Name:** `TIKAL_BASE_URL`
- **Value:** `http://arielsip.com`
- **Add**

### Переменная 2:
- **Name:** `TIKAL_API_KEY`
- **Value:** `YOUR_TIKAL_API_KEY`
- **Add**

### Переменная 3:
- **Name:** `TIKAL_FORMAT`
- **Value:** `json`
- **Add**

### Переменная 4 (опционально):
- **Name:** `PORT`
- **Value:** `5000`
- **Add**

---

## 📝 Шаг 2: Настройте команду запуска

1. Найдите раздел **"Deploy"** или **"Start Command"**
2. В поле **"Start Command"** введите:
   ```
   python zoho_call_service_production.py
   ```
3. Сохраните

---

## 📝 Шаг 3: Переразверните

1. Перейдите на вкладку **"Deployments"**
2. Нажмите **"Redeploy"** или сделайте новый коммит в GitHub
3. Дождитесь завершения развертывания

---

## ✅ Готово!

После развертывания:

1. **Проверьте логи** - должны увидеть успешный запуск
2. **Найдите ваш домен** в разделе "Networking"
3. **Проверьте health:** `https://your-app.up.railway.app/health`

---

## 🆘 Если ошибка

См. подробную инструкцию: `RAILWAY_SETTINGS_GUIDE.md`
