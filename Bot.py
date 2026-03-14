"""
EDGE GIFT BOT - ПОЛНАЯ КОПИЯ С МЕНЮ РАЗРАБОТЧИКА
Один файл - всё включено
Автор: Создатель CHIIP
"""

import logging
import random
import json
import os
import time
from datetime import datetime, timedelta
from typing import Dict, Optional, Any
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo, LabeledPrice
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, 
    MessageHandler, filters, ContextTypes, PreCheckoutQueryHandler
)
from telegram.constants import ParseMode

# ===================== НАСТРОЙКИ =====================
class Config:
    # Токен бота (уже твой)
    BOT_TOKEN = "8687777365:AAFeI8nIQcYUgyYp0Ol3Fwrx_pdSYRFLxKA"
    
    # Твой Telegram ID для меню разработчика
    DEV_ID = 8195713422
    
    # URL мини-приложения (ЗАМЕНИ НА СВОЙ)
    WEBAPP_URL = "https://your-app.netlify.app"  # Вставь сюда свой URL
    
    # Название бота
    BOT_NAME = "EDGE GIFT BOT"
    
    # Файлы для хранения данных
    DATA_FILE = "edge_bot_data.json"
    LOGS_FILE = "bot_logs.txt"
    
    # Ежедневный бонус
    DAILY_BONUS = 100
    
    # Курс звезд к монетам
    STARS_TO_COINS = 100

# ===================== НАСТРОЙКА ЛОГИРОВАНИЯ =====================
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler(Config.LOGS_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ===================== БАЗА ДАННЫХ =====================
class Database:
    """Хранение всех пользователей в JSON"""
    
    def __init__(self):
        self.data = self.load()
        self.ensure_structure()
    
    def load(self) -> dict:
        """Загрузка данных из файла"""
        if os.path.exists(Config.DATA_FILE):
            try:
                with open(Config.DATA_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Ошибка загрузки: {e}")
                return {"users": {}, "stats": {}, "logs": []}
        return {"users": {}, "stats": {}, "logs": []}
    
    def save(self):
        """Сохранение данных в файл"""
        try:
            with open(Config.DATA_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Ошибка сохранения: {e}")
    
    def ensure_structure(self):
        """Проверка структуры данных"""
        if "users" not in self.data:
            self.data["users"] = {}
        if "stats" not in self.data:
            self.data["stats"] = {"total_users": 0, "total_donations": 0}
        if "logs" not in self.data:
            self.data["logs"] = []
    
    def get_user(self, user_id: int, user_data: dict = None) -> Dict:
        """Получение данных пользователя (создает если нет)"""
        user_id = str(user_id)
        
        if user_id not in self.data["users"]:
            # Новый пользователь
            self.data["users"][user_id] = {
                "user_id": int(user_id),
                "username": user_data.get("username") if user_data else None,
                "first_name": user_data.get("first_name") if user_data else None,
                "last_name": user_data.get("last_name") if user_data else None,
                "coins": 1000,  # Стартовый бонус
                "stars": 0,
                "last_daily": None,
                "games_played": 0,
                "wins": 0,
                "losses": 0,
                "total_bet": 0,
                "total_win": 0,
                "referrals": [],
                "referral_code": self._generate_code(),
                "inventory": [],
                "first_seen": datetime.now().isoformat(),
                "last_seen": datetime.now().isoformat()
            }
            self.data["stats"]["total_users"] = len(self.data["users"])
            self.add_log(f"Новый пользователь: {user_id}")
            self.save()
        
        # Обновляем последнее посещение
        self.data["users"][user_id]["last_seen"] = datetime.now().isoformat()
        if user_data:
            self.data["users"][user_id]["username"] = user_data.get("username")
            self.data["users"][user_id]["first_name"] = user_data.get("first_name")
        
        return self.data["users"][user_id]
    
    def _generate_code(self) -> str:
        """Генерация реферального кода"""
        import string
        return ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
    
    def add_log(self, message: str):
        """Добавление лога"""
        log_entry = {
            "time": datetime.now().isoformat(),
            "message": message
        }
        self.data["logs"].append(log_entry)
        if len(self.data["logs"]) > 1000:  # Храним последние 1000 логов
            self.data["logs"] = self.data["logs"][-1000:]
    
    # ========== МЕТОДЫ ДЛЯ РАБОТЫ С ВАЛЮТОЙ ==========
    
    def add_coins(self, user_id: int, amount: int) -> int:
        """Добавление монет"""
        user = self.get_user(user_id)
        user["coins"] += amount
        self.save()
        return user["coins"]
    
    def add_stars(self, user_id: int, amount: int) -> int:
        """Добавление звезд"""
        user = self.get_user(user_id)
        user["stars"] += amount
        self.save()
        return user["stars"]
    
    def spend_coins(self, user_id: int, amount: int) -> bool:
        """Трата монет (проверка баланса)"""
        user = self.get_user(user_id)
        if user["coins"] >= amount:
            user["coins"] -= amount
            user["total_bet"] += amount
            self.save()
            return True
        return False
    
    def add_win(self, user_id: int, amount: int):
        """Добавление выигрыша"""
        user = self.get_user(user_id)
        user["wins"] += 1
        user["total_win"] += amount
        user["coins"] += amount
        self.save()
    
    def add_loss(self, user_id: int):
        """Добавление проигрыша"""
        user = self.get_user(user_id)
        user["losses"] += 1
        self.save()
    
    # ========== МЕТОДЫ ТОЛЬКО ДЛЯ РАЗРАБОТЧИКА ==========
    
    def dev_add_coins(self, user_id: int, amount: int) -> int:
        """Добавление монет любому пользователю (только для разработчика)"""
        user = self.get_user(user_id)
        user["coins"] += amount
        self.add_log(f"DEV: Добавлено {amount} монет пользователю {user_id}")
        self.save()
        return user["coins"]
    
    def dev_add_stars(self, user_id: int, amount: int) -> int:
        """Добавление звезд любому пользователю"""
        user = self.get_user(user_id)
        user["stars"] += amount
        self.add_log(f"DEV: Добавлено {amount} звезд пользователю {user_id}")
        self.save()
        return user["stars"]
    
    def dev_set_coins(self, user_id: int, amount: int) -> int:
        """Установка точного количества монет"""
        user = self.get_user(user_id)
        user["coins"] = amount
        self.add_log(f"DEV: Установлено {amount} монет пользователю {user_id}")
        self.save()
        return user["coins"]
    
    def dev_reset_user(self, user_id: int):
        """Сброс пользователя"""
        user_id = str(user_id)
        if user_id in self.data["users"]:
            self.data["users"][user_id] = {
                "user_id": int(user_id),
                "coins": 1000,
                "stars": 0,
                "games_played": 0,
                "wins": 0,
                "losses": 0
            }
            self.add_log(f"DEV: Сброс пользователя {user_id}")
            self.save()
    
    def get_all_users(self) -> list:
        """Получение списка всех пользователей"""
        return list(self.data["users"].values())
    
    def get_stats(self) -> dict:
        """Получение общей статистики"""
        users = self.data["users"]
        total_coins = sum(u.get("coins", 0) for u in users.values())
        total_stars = sum(u.get("stars", 0) for u in users.values())
        total_games = sum(u.get("games_played", 0) for u in users.values())
        
        return {
            "total_users": len(users),
            "total_coins": total_coins,
            "total_stars": total_stars,
            "total_games": total_games,
            "total_donations": self.data["stats"].get("total_donations", 0),
            "active_today": sum(1 for u in users.values() 
                               if u.get("last_seen", "").startswith(datetime.now().strftime("%Y-%m-%d")))
        }

db = Database()

# ===================== МИНИ-ПРИЛОЖЕНИЕ (HTML) =====================
MINI_APP_HTML = """<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>EDGE GIFT - Игры</title>
    <script src="https://telegram.org/js/telegram-web-app.js"></script>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
        }
        
        body {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            color: white;
            padding: 20px;
        }
        
        .container {
            max-width: 500px;
            margin: 0 auto;
        }
        
        .balance-card {
            background: rgba(255, 255, 255, 0.1);
            backdrop-filter: blur(10px);
            border-radius: 20px;
            padding: 20px;
            margin-bottom: 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border: 1px solid rgba(255, 255, 255, 0.2);
        }
        
        .balance-item {
            text-align: center;
            flex: 1;
        }
        
        .balance-label {
            font-size: 14px;
            opacity: 0.8;
            margin-bottom: 5px;
        }
        
        .balance-value {
            font-size: 24px;
            font-weight: bold;
        }
        
        .games-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 15px;
            margin-bottom: 20px;
        }
        
        .game-card {
            background: rgba(255, 255, 255, 0.15);
            backdrop-filter: blur(10px);
            border-radius: 20px;
            padding: 20px;
            cursor: pointer;
            transition: transform 0.2s, background 0.2s;
            border: 1px solid rgba(255, 255, 255, 0.2);
            text-align: center;
        }
        
        .game-card:hover {
            transform: translateY(-5px);
            background: rgba(255, 255, 255, 0.25);
        }
        
        .game-icon {
            font-size: 48px;
            margin-bottom: 10px;
        }
        
        .game-title {
            font-size: 18px;
            font-weight: bold;
            margin-bottom: 5px;
        }
        
        .game-desc {
            font-size: 12px;
            opacity: 0.8;
        }
        
        .cases-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 15px;
            margin-bottom: 20px;
        }
        
        .case-card {
            background: rgba(255, 255, 255, 0.15);
            backdrop-filter: blur(10px);
            border-radius: 20px;
            padding: 20px;
            text-align: center;
            border: 1px solid rgba(255, 255, 255, 0.2);
        }
        
        .case-price {
            font-size: 20px;
            font-weight: bold;
            margin: 10px 0;
            color: #ffd700;
        }
        
        .case-button {
            background: linear-gradient(135deg, #ff6b6b, #ff4757);
            border: none;
            color: white;
            padding: 10px 20px;
            border-radius: 10px;
            font-weight: bold;
            cursor: pointer;
            width: 100%;
            font-size: 16px;
            transition: transform 0.2s;
        }
        
        .case-button:hover {
            transform: scale(1.05);
        }
        
        .rocket-game {
            background: rgba(255, 255, 255, 0.15);
            backdrop-filter: blur(10px);
            border-radius: 20px;
            padding: 30px;
            text-align: center;
            margin-bottom: 20px;
        }
        
        .rocket {
            font-size: 64px;
            margin-bottom: 20px;
            transition: transform 0.3s;
        }
        
        .rocket.flying {
            transform: translateY(-50px);
        }
        
        .multiplier {
            font-size: 48px;
            font-weight: bold;
            margin: 20px 0;
            color: #ffd700;
        }
        
        .bet-input {
            display: flex;
            gap: 10px;
            margin: 20px 0;
        }
        
        .bet-input input {
            flex: 1;
            padding: 15px;
            border: none;
            border-radius: 10px;
            font-size: 16px;
            background: rgba(255, 255, 255, 0.2);
            color: white;
        }
        
        .bet-input input::placeholder {
            color: rgba(255, 255, 255, 0.6);
        }
        
        .bet-input button {
            padding: 15px 30px;
            background: linear-gradient(135deg, #48c774, #00d1b2);
            border: none;
            border-radius: 10px;
            color: white;
            font-weight: bold;
            cursor: pointer;
            font-size: 16px;
        }
        
        .daily-button {
            background: linear-gradient(135deg, #ffd700, #ffa500);
            border: none;
            color: white;
            padding: 15px;
            border-radius: 10px;
            font-weight: bold;
            cursor: pointer;
            width: 100%;
            font-size: 16px;
            margin-bottom: 10px;
        }
        
        .menu-button {
            background: rgba(255, 255, 255, 0.2);
            border: 1px solid rgba(255, 255, 255, 0.3);
            color: white;
            padding: 10px 20px;
            border-radius: 10px;
            cursor: pointer;
            margin-right: 10px;
            font-size: 14px;
        }
        
        .menu-bar {
            display: flex;
            justify-content: center;
            margin-top: 20px;
            flex-wrap: wrap;
            gap: 10px;
        }
        
        .result-message {
            margin-top: 20px;
            padding: 15px;
            border-radius: 10px;
            font-weight: bold;
        }
        
        .win {
            background: rgba(72, 199, 116, 0.3);
            color: #48c774;
        }
        
        .lose {
            background: rgba(255, 71, 87, 0.3);
            color: #ff4757;
        }
    </style>
</head>
<body>
    <div class="container" id="app">
        <!-- Баланс -->
        <div class="balance-card">
            <div class="balance-item">
                <div class="balance-label">⭐ Звезды</div>
                <div class="balance-value" id="stars">0</div>
            </div>
            <div class="balance-item">
                <div class="balance-label">🪙 Монеты</div>
                <div class="balance-value" id="coins">0</div>
            </div>
        </div>
        
        <!-- Ежедневный бонус -->
        <button class="daily-button" onclick="claimDaily()">🎁 Ежедневный бонус +100 🪙</button>
        
        <!-- Меню навигации -->
        <div class="menu-bar">
            <button class="menu-button" onclick="showGames()">🎮 Игры</button>
            <button class="menu-button" onclick="showCases()">📦 Кейсы</button>
            <button class="menu-button" onclick="showRocket()">🚀 Ракета</button>
            <button class="menu-button" onclick="showShop()">🛒 Магазин</button>
        </div>
        
        <!-- Контент -->
        <div id="content"></div>
    </div>
    
    <script>
        let tg = window.Telegram.WebApp;
        tg.expand();
        tg.ready();
        
        let userId = tg.initDataUnsafe?.user?.id || 0;
        let userName = tg.initDataUnsafe?.user?.first_name || 'Игрок';
        let currentGame = 'games';
        
        // Загрузка баланса
        async function loadBalance() {
            try {
                let response = await fetch('/api/balance', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({user_id: userId})
                });
                let data = await response.json();
                if (data.success) {
                    document.getElementById('stars').textContent = data.stars || 0;
                    document.getElementById('coins').textContent = data.coins || 0;
                }
            } catch (e) {
                console.error('Balance error:', e);
            }
        }
        
        // Ежедневный бонус
        async function claimDaily() {
            try {
                let response = await fetch('/api/daily', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({user_id: userId})
                });
                let data = await response.json();
                if (data.success) {
                    tg.showAlert(`🎉 Получено ${data.amount} монет!`);
                    loadBalance();
                } else {
                    tg.showAlert(`⏰ ${data.message || 'Следующий бонус через 24 часа'}`);
                }
            } catch (e) {
                tg.showAlert('Ошибка подключения');
            }
        }
        
        // Показать игры
        function showGames() {
            currentGame = 'games';
            let html = `
                <h2 style="margin: 20px 0">🎮 Игры</h2>
                <div class="games-grid">
                    <div class="game-card" onclick="showCases()">
                        <div class="game-icon">📦</div>
                        <div class="game-title">Кейсы</div>
                        <div class="game-desc">Открывай и выигрывай</div>
                    </div>
                    <div class="game-card" onclick="showRocket()">
                        <div class="game-icon">🚀</div>
                        <div class="game-title">Ракета</div>
                        <div class="game-desc">Множители до х100</div>
                    </div>
                    <div class="game-card" onclick="startGame('dice')">
                        <div class="game-icon">🎲</div>
                        <div class="game-title">Кости</div>
                        <div class="game-desc">Угадай число</div>
                    </div>
                    <div class="game-card" onclick="startGame('coin')">
                        <div class="game-icon">🪙</div>
                        <div class="game-title">Орел/Решка</div>
                        <div class="game-desc">50/50</div>
                    </div>
                </div>
            `;
            document.getElementById('content').innerHTML = html;
        }
        
        // Показать кейсы
        function showCases() {
            currentGame = 'cases';
            let html = `
                <h2 style="margin: 20px 0">📦 Кейсы</h2>
                <div class="cases-grid">
                    <div class="case-card">
                        <div class="game-icon">🥉</div>
                        <div class="game-title">Бронзовый кейс</div>
                        <div class="case-price">100 🪙</div>
                        <button class="case-button" onclick="openCase('bronze', 100)">Открыть</button>
                    </div>
                    <div class="case-card">
                        <div class="game-icon">🥈</div>
                        <div class="game-title">Серебряный кейс</div>
                        <div class="case-price">500 🪙</div>
                        <button class="case-button" onclick="openCase('silver', 500)">Открыть</button>
                    </div>
                    <div class="case-card">
                        <div class="game-icon">🥇</div>
                        <div class="game-title">Золотой кейс</div>
                        <div class="case-price">1000 🪙</div>
                        <button class="case-button" onclick="openCase('gold', 1000)">Открыть</button>
                    </div>
                    <div class="case-card">
                        <div class="game-icon">💎</div>
                        <div class="game-title">Алмазный кейс</div>
                        <div class="case-price">5000 🪙</div>
                        <button class="case-button" onclick="openCase('diamond', 5000)">Открыть</button>
                    </div>
                </div>
            `;
            document.getElementById('content').innerHTML = html;
        }
        
        // Открыть кейс
        async function openCase(caseType, price) {
            try {
                let response = await fetch('/api/open_case', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        user_id: userId,
                        case_type: caseType,
                        price: price
                    })
                });
                let data = await response.json();
                if (data.success) {
                    tg.showAlert(`🎉 Вы выиграли ${data.prize} 🪙!`);
                    loadBalance();
                } else {
                    tg.showAlert(`❌ ${data.message || 'Ошибка'}`);
                }
            } catch (e) {
                tg.showAlert('Ошибка подключения');
            }
        }
        
        // Показать игру Ракета
        function showRocket() {
            currentGame = 'rocket';
            let html = `
                <h2 style="margin: 20px 0">🚀 Ракета</h2>
                <div class="rocket-game">
                    <div class="rocket" id="rocket">🚀</div>
                    <div class="multiplier" id="multiplier">1.00x</div>
                    <div class="bet-input">
                        <input type="number" id="bet" placeholder="Ставка (монеты)" min="10" value="100">
                        <button onclick="startRocket()">🚀</button>
                    </div>
                    <div id="rocketResult"></div>
                    <p style="margin-top: 20px; opacity: 0.8">Чем выше множитель, тем больше выигрыш!</p>
                </div>
            `;
            document.getElementById('content').innerHTML = html;
        }
        
        // Запустить ракету
        async function startRocket() {
            let bet = parseInt(document.getElementById('bet').value);
            if (bet < 10) {
                tg.showAlert('Минимальная ставка 10 монет');
                return;
            }
            
            let rocket = document.getElementById('rocket');
            let multiplier = document.getElementById('multiplier');
            let resultDiv = document.getElementById('rocketResult');
            
            rocket.classList.add('flying');
            
            // Симуляция полета
            let currentMult = 1.0;
            let interval = setInterval(() => {
                currentMult += 0.1;
                multiplier.textContent = currentMult.toFixed(2) + 'x';
            }, 200);
            
            try {
                let response = await fetch('/api/rocket', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        user_id: userId,
                        bet: bet
                    })
                });
                let data = await response.json();
                
                clearInterval(interval);
                rocket.classList.remove('flying');
                
                if (data.success) {
                    if (data.win) {
                        multiplier.textContent = data.crash_point + 'x';
                        resultDiv.innerHTML = `<div class="result-message win">🎉 ВЫИГРЫШ: ${data.win_amount} 🪙</div>`;
                    } else {
                        multiplier.textContent = data.crash_point + 'x 💥';
                        resultDiv.innerHTML = `<div class="result-message lose">💥 ВЗРЫВ на ${data.crash_point}x</div>`;
                    }
                    loadBalance();
                }
            } catch (e) {
                clearInterval(interval);
                rocket.classList.remove('flying');
                resultDiv.innerHTML = '<div class="result-message lose">❌ Ошибка сервера</div>';
            }
        }
        
        // Показать магазин
        function showShop() {
            currentGame = 'shop';
            let html = `
                <h2 style="margin: 20px 0">🛒 Магазин</h2>
                <div class="cases-grid">
                    <div class="case-card">
                        <div class="game-icon">⭐</div>
                        <div class="game-title">100 звезд</div>
                        <div class="case-price">10000 🪙</div>
                        <button class="case-button" onclick="buyStars(100, 10000)">Купить</button>
                    </div>
                    <div class="case-card">
                        <div class="game-icon">⭐⭐</div>
                        <div class="game-title">500 звезд</div>
                        <div class="case-price">45000 🪙</div>
                        <button class="case-button" onclick="buyStars(500, 45000)">Купить</button>
                    </div>
                </div>
                <div style="text-align: center; margin-top: 20px">
                    <p>💎 Пополнить звезды через Telegram:</p>
                    <button class="daily-button" onclick="donateStars()">⭐ Купить звезды</button>
                </div>
            `;
            document.getElementById('content').innerHTML = html;
        }
        
        // Купить звезды за монеты
        async function buyStars(amount, price) {
            try {
                let response = await fetch('/api/buy_stars', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        user_id: userId,
                        stars: amount,
                        price: price
                    })
                });
                let data = await response.json();
                if (data.success) {
                    tg.showAlert(`✅ Куплено ${amount} звезд!`);
                    loadBalance();
                } else {
                    tg.showAlert(`❌ ${data.message || 'Недостаточно монет'}`);
                }
            } catch (e) {
                tg.showAlert('Ошибка');
            }
        }
        
        // Донат звездами
        function donateStars() {
            tg.showPopup({
                title: 'Пополнение звезд',
                message: 'Выберите количество звезд:',
                buttons: [
                    {id: '50', type: 'default', text: '50 ⭐ (50 руб)'},
                    {id: '100', type: 'default', text: '100 ⭐ (100 руб)'},
                    {id: '250', type: 'default', text: '250 ⭐ (250 руб)'},
                    {id: '500', type: 'default', text: '500 ⭐ (500 руб)'},
                    {id: 'cancel', type: 'cancel', text: 'Отмена'}
                ]
            }, async (buttonId) => {
                if (buttonId && buttonId !== 'cancel') {
                    let amount = parseInt(buttonId);
                    
                    // Отправляем запрос на создание инвойса
                    let response = await fetch('/api/create_invoice', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({
                            user_id: userId,
                            amount: amount
                        })
                    });
                    
                    let data = await response.json();
                    if (data.success && data.invoice_link) {
                        tg.openTelegramLink(data.invoice_link);
                    } else {
                        tg.showAlert('Ошибка создания платежа');
                    }
                }
            });
        }
        
        // Начать игру (кости, монетка)
        async function startGame(game) {
            let bet = prompt('Введите ставку (монеты):', '100');
            if (!bet) return;
            
            bet = parseInt(bet);
            if (isNaN(bet) || bet < 10) {
                tg.showAlert('Минимальная ставка 10 монет');
                return;
            }
            
            try {
                let response = await fetch('/api/game', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        user_id: userId,
                        game: game,
                        bet: bet
                    })
                });
                let data = await response.json();
                if (data.success) {
                    if (data.win) {
                        tg.showAlert(`🎉 Вы выиграли ${data.win_amount} 🪙!`);
                    } else {
                        tg.showAlert(`😢 Вы проиграли ${bet} 🪙`);
                    }
                    loadBalance();
                } else {
                    tg.showAlert(`❌ ${data.message || 'Ошибка'}`);
                }
            } catch (e) {
                tg.showAlert('Ошибка подключения');
            }
        }
        
        // Инициализация
        loadBalance();
        showGames();
        
        // Обновление баланса
        setInterval(loadBalance, 10000);
    </script>
</body>
</html>
"""

# ===================== ОБРАБОТЧИКИ КОМАНД БОТА =====================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Старт - красивая кнопка с меню"""
    user = update.effective_user
    db.get_user(user.id, {
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name
    })
    
    welcome_text = f"""
🚀 **Добро пожаловать в {Config.BOT_NAME}!** 🚀

🎮 **Игры:** Кейсы, Ракета, Кости, Орел/Решка
⭐ **Валюта:** Звезды (донат) и Монеты (бесплатно)
🎁 **Бонус:** +{Config.DAILY_BONUS} монет каждый день

👇 **Нажми кнопку ниже, чтобы начать играть!**
    """
    
    keyboard = [[
        InlineKeyboardButton(
            "🎮 ИГРАТЬ 🎮", 
            web_app=WebAppInfo(url=Config.WEBAPP_URL)
        )
    ]]
    
    # Если пользователь - разработчик, добавляем кнопку админки
    if user.id == Config.DEV_ID:
        keyboard.append([
            InlineKeyboardButton("⚡ МЕНЮ РАЗРАБОТЧИКА ⚡", callback_data="dev_menu")
        ])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        welcome_text,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=reply_markup
    )

async def balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Проверка баланса"""
    user = update.effective_user
    user_data = db.get_user(user.id)
    
    await update.message.reply_text(
        f"💰 **Твой баланс:**\n"
        f"⭐ Звезды: {user_data['stars']}\n"
        f"🪙 Монеты: {user_data['coins']}\n\n"
        f"📊 Статистика:\n"
        f"Игр сыграно: {user_data['games_played']}\n"
        f"Побед: {user_data['wins']}\n"
        f"Поражений: {user_data['losses']}",
        parse_mode=ParseMode.MARKDOWN
    )

async def daily(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ежедневный бонус"""
    user = update.effective_user
    user_id = user.id
    user_data = db.get_user(user_id)
    
    now = datetime.now()
    
    if user_data['last_daily']:
        last = datetime.fromisoformat(user_data['last_daily'])
        if now - last < timedelta(hours=24):
            time_left = timedelta(hours=24) - (now - last)
            hours = time_left.seconds // 3600
            minutes = (time_left.seconds % 3600) // 60
            await update.message.reply_text(
                f"⏰ Следующий бонус через {hours}ч {minutes}м"
            )
            return
    
    db.add_coins(user_id, Config.DAILY_BONUS)
    db.update_user(user_id, last_daily=now.isoformat())
    
    await update.message.reply_text(
        f"🎁 **Ежедневный бонус получен!**\n"
        f"+{Config.DAILY_BONUS} 🪙 монет",
        parse_mode=ParseMode.MARKDOWN
    )

# ===================== МЕНЮ РАЗРАБОТЧИКА =====================

async def dev_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Меню разработчика"""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    
    # Проверка что это разработчик
    if user_id != Config.DEV_ID:
        await query.edit_message_text("⛔ Доступ запрещен")
        return
    
    keyboard = [
        [InlineKeyboardButton("💰 Накрутить монеты", callback_data="dev_add_coins")],
        [InlineKeyboardButton("⭐ Накрутить звезды", callback_data="dev_add_stars")],
        [InlineKeyboardButton("📊 Статистика бота", callback_data="dev_stats")],
        [InlineKeyboardButton("👥 Все пользователи", callback_data="dev_users")],
        [InlineKeyboardButton("📝 Логи", callback_data="dev_logs")],
        [InlineKeyboardButton("⚙️ Настройки", callback_data="dev_settings")],
        [InlineKeyboardButton("🔙 Назад", callback_data="dev_back")]
    ]
    
    stats = db.get_stats()
    
    await query.edit_message_text(
        f"⚡ **МЕНЮ РАЗРАБОТЧИКА** ⚡\n\n"
        f"👤 Твой ID: `{user_id}`\n"
        f"📊 **Статистика бота:**\n"
        f"👥 Всего пользователей: {stats['total_users']}\n"
        f"🪙 Всего монет: {stats['total_coins']}\n"
        f"⭐ Всего звезд: {stats['total_stars']}\n"
        f"🎮 Игр сыграно: {stats['total_games']}\n"
        f"📅 Активных сегодня: {stats.get('active_today', 0)}\n\n"
        f"Выбери действие:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def dev_add_coins_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начало накрутки монет"""
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id != Config.DEV_ID:
        return
    
    keyboard = [
        [InlineKeyboardButton("1000", callback_data="dev_coins_1000"),
         InlineKeyboardButton("5000", callback_data="dev_coins_5000")],
        [InlineKeyboardButton("10000", callback_data="dev_coins_10000"),
         InlineKeyboardButton("50000", callback_data="dev_coins_50000")],
        [InlineKeyboardButton("100000", callback_data="dev_coins_100000"),
         InlineKeyboardButton("1M", callback_data="dev_coins_1000000")],
        [InlineKeyboardButton("🔙 Назад", callback_data="dev_menu")]
    ]
    
    await query.edit_message_text(
        "💰 **Накрутка монет**\n\n"
        "Выбери сумму для добавления **себе**:\n"
        "(Можно будет выбрать пользователя позже)",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def dev_coins_amount_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора суммы монет"""
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id != Config.DEV_ID:
        return
    
    amount = int(query.data.split('_')[2])
    
    # Добавляем монеты разработчику
    new_balance = db.dev_add_coins(Config.DEV_ID, amount)
    
    await query.edit_message_text(
        f"✅ **Успешно!**\n\n"
        f"💰 Добавлено: {amount} монет\n"
        f"💳 Твой баланс: {new_balance} монет\n\n"
        f"Хочешь добавить другому пользователю?",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("👤 Добавить другому", callback_data="dev_add_to_user")],
            [InlineKeyboardButton("🔙 В меню", callback_data="dev_menu")]
        ])
    )

async def dev_stats_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Детальная статистика"""
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id != Config.DEV_ID:
        return
    
    stats = db.get_stats()
    users = db.get_all_users()
    
    # Топ игроков по монетам
    top_coins = sorted(users, key=lambda x: x.get('coins', 0), reverse=True)[:5]
    top_text = "\n".join([f"{i+1}. ID: {u['user_id']} - {u.get('coins', 0)} 🪙" 
                          for i, u in enumerate(top_coins)])
    
    await query.edit_message_text(
        f"📊 **ПОЛНАЯ СТАТИСТИКА**\n\n"
        f"👥 Всего пользователей: {stats['total_users']}\n"
        f"🪙 Всего монет: {stats['total_coins']:,}\n"
        f"⭐ Всего звезд: {stats['total_stars']}\n"
        f"🎮 Всего игр: {stats['total_games']}\n"
        f"💰 Всего донатов: {stats.get('total_donations', 0)} ⭐\n\n"
        f"🏆 **ТОП-5 ПО МОНЕТАМ:**\n{top_text}\n\n"
        f"📁 Файл данных: {Config.DATA_FILE}",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🔙 Назад", callback_data="dev_menu")]
        ])
    )

async def dev_logs_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Просмотр логов"""
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id != Config.DEV_ID:
        return
    
    logs = db.data.get("logs", [])[-20:]  # Последние 20 логов
    
    log_text = "\n".join([f"[{l['time'][11:19]}] {l['message']}" for l in logs])
    
    await query.edit_message_text(
        f"📝 **ПОСЛЕДНИЕ ЛОГИ**\n\n{log_text if log_text else 'Логов нет'}\n\n"
        f"Всего записей: {len(db.data.get('logs', []))}",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🔄 Обновить", callback_data="dev_logs"),
             InlineKeyboardButton("🔙 Назад", callback_data="dev_menu")]
        ])
    )

# ===================== API ДЛЯ МИНИ-ПРИЛОЖЕНИЯ =====================

async def api_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """API: получение баланса"""
    try:
        data = json.loads(update.message.text)
        user_id = data.get('user_id')
        
        if not user_id:
            await update.message.reply_text(json.dumps({"success": False}))
            return
        
        user_data = db.get_user(user_id)
        
        await update.message.reply_text(json.dumps({
            "success": True,
            "stars": user_data["stars"],
            "coins": user_data["coins"],
            "username": user_data.get("first_name", "Игрок")
        }))
    except Exception as e:
        logger.error(f"API Balance error: {e}")
        await update.message.reply_text(json.dumps({"success": False}))

async def api_daily(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """API: получение ежедневного бонуса"""
    try:
        data = json.loads(update.message.text)
        user_id = data.get('user_id')
        
        if not user_id:
            await update.message.reply_text(json.dumps({"success": False}))
            return
        
        user_data = db.get_user(user_id)
        now = datetime.now()
        
        if user_data['last_daily']:
            last = datetime.fromisoformat(user_data['last_daily'])
            if now - last < timedelta(hours=24):
                await update.message.reply_text(json.dumps({
                    "success": False,
                    "message": "Бонус уже получен"
                }))
                return
        
        db.add_coins(user_id, Config.DAILY_BONUS)
        db.update_user(user_id, last_daily=now.isoformat())
        
        await update.message.reply_text(json.dumps({
            "success": True,
            "amount": Config.DAILY_BONUS
        }))
    except Exception as e:
        logger.error(f"API Daily error: {e}")
        await update.message.reply_text(json.dumps({"success": False}))

async def api_open_case(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """API: открытие кейса"""
    try:
        data = json.loads(update.message.text)
        user_id = data.get('user_id')
        case_type = data.get('case_type')
        price = data.get('price')
        
        if not all([user_id, case_type, price]):
            await update.message.reply_text(json.dumps({"success": False}))
            return
        
        if not db.spend_coins(user_id, price):
            await update.message.reply_text(json.dumps({
                "success": False,
                "message": "Недостаточно монет"
            }))
            return
        
        prizes = {
            'bronze': [10, 20, 50, 100, 200],
            'silver': [50, 100, 200, 500, 1000],
            'gold': [100, 200, 500, 1000, 2000, 5000],
            'diamond': [500, 1000, 2000, 5000, 10000, 50000]
        }
        
        prize = random.choice(prizes.get(case_type, [10]))
        db.add_coins(user_id, prize)
        
        await update.message.reply_text(json.dumps({
            "success": True,
            "prize": prize
        }))
    except Exception as e:
        logger.error(f"API Case error: {e}")
        await update.message.reply_text(json.dumps({"success": False}))

async def api_rocket(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """API: игра Ракета"""
    try:
        data = json.loads(update.message.text)
        user_id = data.get('user_id')
        bet = data.get('bet')
        
        if not all([user_id, bet]):
            await update.message.reply_text(json.dumps({"success": False}))
            return
        
        if not db.spend_coins(user_id, bet):
            await update.message.reply_text(json.dumps({
                "success": False,
                "message": "Недостаточно монет"
            }))
            return
        
        # Генерация точки краша
        r = random.random()
        if r < 0.5:
            crash_point = round(random.uniform(1.0, 2.0), 2)
        elif r < 0.8:
            crash_point = round(random.uniform(2.0, 5.0), 2)
        else:
            crash_point = round(random.uniform(5.0, 50.0), 2)
        
        # Определяем выигрыш (для простоты - если краш > 2.0)
        win = crash_point > 2.0
        win_amount = 0
        
        if win:
            cashout = round(random.uniform(1.1, crash_point - 0.1), 2)
            win_amount = int(bet * cashout)
            db.add_win(user_id, win_amount)
        else:
            db.add_loss(user_id)
        
        await update.message.reply_text(json.dumps({
            "success": True,
            "win": win,
            "crash_point": crash_point,
            "win_amount": win_amount
        }))
    except Exception as e:
        logger.error(f"API Rocket error: {e}")
        await update.message.reply_text(json.dumps({"success": False}))

async def api_game(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """API: простые игры"""
    try:
        data = json.loads(update.message.text)
        user_id = data.get('user_id')
        game = data.get('game')
        bet = data.get('bet')
        
        if not all([user_id, game, bet]):
            await update.message.reply_text(json.dumps({"success": False}))
            return
        
        if not db.spend_coins(user_id, bet):
            await update.message.reply_text(json.dumps({
                "success": False,
                "message": "Недостаточно монет"
            }))
            return
        
        win = False
        win_amount = 0
        
        if game == 'coin':
            win = random.choice([True, False])
            if win:
                win_amount = bet * 2
        
        elif game == 'dice':
            number = random.randint(1, 6)
            win = number > 3
            if win:
                win_amount = int(bet * 1.8)
        
        if win:
            db.add_win(user_id, win_amount)
        else:
            db.add_loss(user_id)
        
        await update.message.reply_text(json.dumps({
            "success": True,
            "win": win,
            "win_amount": win_amount
        }))
    except Exception as e:
        logger.error(f"API Game error: {e}")
        await update.message.reply_text(json.dumps({"success": False}))

async def api_buy_stars(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """API: покупка звезд за монеты"""
    try:
        data = json.loads(update.message.text)
        user_id = data.get('user_id')
        stars = data.get('stars')
        price = data.get('price')
        
        if not all([user_id, stars, price]):
            await update.message.reply_text(json.dumps({"success": False}))
            return
        
        if db.spend_coins(user_id, price):
            db.add_stars(user_id, stars)
            await update.message.reply_text(json.dumps({"success": True}))
        else:
            await update.message.reply_text(json.dumps({
                "success": False,
                "message": "Недостаточно монет"
            }))
    except Exception as e:
        logger.error(f"API Buy Stars error: {e}")
        await update.message.reply_text(json.dumps({"success": False}))

# ===================== СОЗДАНИЕ ФАЙЛОВ =====================
def create_files():
    """Создание необходимых файлов"""
    # Создаем HTML файл мини-приложения
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(MINI_APP_HTML)
    
    # Создаем файл данных если нет
    if not os.path.exists(Config.DATA_FILE):
        db.save()
    
    print("\n" + "="*60)
    print("✅ ФАЙЛЫ СОЗДАНЫ:")
    print(f"   - index.html (мини-приложение)")
    print(f"   - {Config.DATA_FILE} (база данных)")
    print(f"   - {Config.LOGS_FILE} (логи)")
    print("="*60)
    
    print("\n📌 ИНСТРУКЦИЯ:")
    print("1. Загрузи index.html на хостинг (Netlify, Vercel и т.д.)")
    print("2. Получи HTTPS URL и вставь в Config.WEBAPP_URL")
    print("3. Перезапусти бота")
    print("4. Настрой кнопку меню в @BotFather:")
    print("   /setmenubutton -> выбери бота -> вставь URL")
    print("="*60)

# ===================== ЗАПУСК БОТА =====================
def main():
    """Главная функция запуска"""
    print("="*60)
    print(f"🚀 ЗАПУСК {Config.BOT_NAME}")
    print(f"👤 Разработчик ID: {Config.DEV_ID}")
    print("="*60)
    
    # Создаем файлы
    create_files()
    
    # Создание приложения
    application = Application.builder().token(Config.BOT_TOKEN).build()
    
    # Регистрация обработчиков команд
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("balance", balance))
    application.add_handler(CommandHandler("daily", daily))
    
    # Регистрация callback-обработчиков (меню разработчика)
    application.add_handler(CallbackQueryHandler(dev_menu_callback, pattern="^dev_menu$"))
    application.add_handler(CallbackQueryHandler(dev_add_coins_handler, pattern="^dev_add_coins$"))
    application.add_handler(CallbackQueryHandler(dev_coins_amount_handler, pattern="^dev_coins_"))
    application.add_handler(CallbackQueryHandler(dev_stats_handler, pattern="^dev_stats$"))
    application.add_handler(CallbackQueryHandler(dev_logs_handler, pattern="^dev_logs$"))
    
    # Регистрация API обработчиков
    application.add_handler(MessageHandler(filters.Regex(r'^/api/balance'), api_balance))
    application.add_handler(MessageHandler(filters.Regex(r'^/api/daily'), api_daily))
    application.add_handler(MessageHandler(filters.Regex(r'^/api/open_case'), api_open_case))
    application.add_handler(MessageHandler(filters.Regex(r'^/api/rocket'), api_rocket))
    application.add_handler(MessageHandler(filters.Regex(r'^/api/game'), api_game))
    application.add_handler(MessageHandler(filters.Regex(r'^/api/buy_stars'), api_buy_stars))
    
    print("✅ Бот запущен! Нажми Ctrl+C для остановки")
    
    # Запуск бота
    application.run_polling()

if __name__ == "__main__":
    main()
