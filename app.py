import os
import logging
import sqlite3
import json
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

# ========== КОНФИГУРАЦИЯ ==========
# ⚠️ ЭТО ИМЯ ПОМЕНЯЕМ ПОЗЖЕ (после создания Heroku приложения)
HEROKU_APP_NAME = "your-heroku-app-name-here"  # ВРЕМЕННОЕ ИМЯ

# ⚠️ Токен бота - будет установлен через переменные окружения
BOT_TOKEN = os.environ.get('BOT_TOKEN', '')
if not BOT_TOKEN:
    logging.error("BOT_TOKEN не установлен! Установите в настройках Heroku.")
    exit(1)

WEB_APP_URL = "https://astounding-pasca-5135c3.netlify.app/"

# Автоматическая генерация URL вебхука
WEBHOOK_HOST = f'https://{HEROKU_APP_NAME}.herokuapp.com'
WEBHOOK_PATH = f'/webhook/{BOT_TOKEN}'
WEBHOOK_URL = f'{WEBHOOK_HOST}{WEBHOOK_PATH}'

# Порт для Heroku (автоматически назначается)
PORT = int(os.environ.get('PORT', 5000))

# ========== НАСТРОЙКА ЛОГГИРОВАНИЯ ==========
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ========== БАЗА ДАННЫХ ==========
def init_db():
    """Инициализация базы данных SQLite"""
    try:
        conn = sqlite3.connect('orders.db')
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                user_name TEXT,
                order_data TEXT,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()
        conn.close()
        logger.info("База данных инициализирована")
    except Exception as e:
        logger.error(f"Ошибка инициализации БД: {e}")

# ========== ОБРАБОТЧИКИ КОМАНД ==========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик команды /start"""
    user = update.effective_user
    
    keyboard = [
        [InlineKeyboardButton("🛍️ Открыть магазин", web_app=WebAppInfo(url=WEB_APP_URL))]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    welcome_text = (
        f"👋 Hello, {user.first_name}!\n\n"
        "🎁 Welcome to our store!\n\n"
        "✨ Here you will find:\n"
        "• Wide range of products\n"
        "• Fast delivery\n"
        "• Convenient payment\n"
        "🛒 Click the button below to open the store and start shopping!"
    )
    
    await update.message.reply_text(
        welcome_text,
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

async def handle_web_app_data(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик данных из веб-приложения"""
    if update.message and update.message.web_app_data:
        try:
            data = json.loads(update.message.web_app_data.data)
            user = update.message.from_user
            
            # Сохраняем заказ в базу данных
            conn = sqlite3.connect('orders.db')
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO orders (user_id, user_name, order_data)
                VALUES (?, ?, ?)
            ''', (user.id, user.first_name, json.dumps(data)))
            
            conn.commit()
            conn.close()
            
            # Формируем сводку заказа
            order_summary = format_order_summary(data)
            
            success_message = (
                "✅ *ЗАКАЗ ПРИНЯТ!*\n\n"
                f"{order_summary}\n"
                "📦 Ваш заказ передан в обработку\n"
                "⏰ Доставка в течение 30-60 минут\n\n"
                "🛒 Хотите сделать еще один заказ? Используйте /start"
            )
            
            await update.message.reply_text(
                success_message, 
                parse_mode='Markdown'
            )
            
            logger.info(f"Новый заказ от пользователя {user.id} ({user.first_name})")
            
        except Exception as e:
            logger.error(f"Ошибка обработки данных веб-приложения: {e}")
            await update.message.reply_text(
                "❌ Произошла ошибка при обработке заказа. Попробуйте еще раз."
            )

def format_order_summary(data):
    """Форматирует сводку заказа"""
    items_text = ""
    total_items = 0
    total_price = 0
    
    for item in data.get('items', []):
        items_text += f"• {item.get('product', '')} - {item.get('color', '')}\n"
        items_text += f"  Количество: {item.get('count', 1)} × {item.get('qty', 0)}g\n"
        items_text += f"  Цена: {item.get('priceGBP', 0)} ₽\n\n"
        total_items += item.get('count', 1)
        total_price += item.get('priceGBP', 0) * item.get('count', 1)
    
    summary = (
        f"🏙 *Город:* {data.get('city', 'Не указан')}\n"
        f"📦 *Товаров:* {total_items} шт.\n"
        f"💰 *Общая сумма:* {total_price} ₽\n\n"
        f"🛒 *Состав заказа:*\n{items_text}"
    )
    
    return summary

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик команды /help"""
    help_text = (
        "🤖 *Доступные команды:*\n\n"
        "/start - Открыть магазин\n"
        "/help - Получить справку\n\n"
        "🛍️ *Как сделать заказ:*\n"
        "1. Нажмите /start\n"
        "2. Открыть магазин\n"
        "3. Выбрать товары\n"
        "4. Оплатить заказ\n"
        "5. Получить уведомление\n\n"
        "📞 *Поддержка:*\n"
        "По всем вопросам обращайтесь к администратору"
    )
    
    await update.message.reply_text(help_text, parse_mode='Markdown')

# ========== ЗАПУСК БОТА ==========
def main() -> None:
    """Основная функция запуска бота"""
    logger.info("Запуск бота...")
    
    # Инициализация БД
    init_db()
    
    # Создание приложения
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Добавление обработчиков
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(MessageHandler(filters.StatusUpdate.WEB_APP_DATA, handle_web_app_data))
    
    # Запуск вебхука
    logger.info(f"Бот запускается на порту {PORT}")
    application.run_webhook(
        listen="0.0.0.0",
        port=PORT,
        webhook_url=WEBHOOK_URL,
        url_path=WEBHOOK_PATH,
    )

if __name__ == '__main__':
    main()