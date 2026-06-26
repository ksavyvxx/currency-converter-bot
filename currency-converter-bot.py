import telebot
import requests
from telebot import types


API_KEY = 'Ваш exchange Rate API key'
bot_token = 'Ваш телеграм бот токен'
bot = telebot.TeleBot(bot_token)

CURRENCIES = ['USD', 'EUR', 'RUB', 'KZT', 'CNY', 'AED', 'AUD', 'JPY', 'CAD']

messages = {
    'ru': {
        'start': 'Выберите язык / Choose language:',
        'base': 'Выберите исходную валюту:',
        'target': 'Выбрано: {}. Теперь выберите целевую валюту:',
        'amount': 'Введите сумму для конвертации:',
        'result': 'Результат:\n{} {} = {:.2f} {}',
        'error': 'Ошибка при получении курса или вводе данных.',
        'help': '**Как пользоваться ботом:**\n\n1. Используйте меню /start.\n2. Отправьте пару валют текстом (напр. USD KZT).\n3. Введите сумму.',
        'invalid_pair': 'Валюта не поддерживается. Доступные: ' + ', '.join(CURRENCIES),
        'back': 'Назад'
    },
    'en': {
        'start': 'Choose language / Выберите язык:',
        'base': 'Select base currency:',
        'target': 'Selected: {}. Now select target currency:',
        'amount': 'Enter the amount to convert:',
        'result': 'Result:\n{} {} = {:.2f} {}',
        'error': 'Error fetching rates or invalid input.',
        'help': '**How to use:**\n\n1. Use /start menu.\n2. Send a currency pair (e.g. USD EUR).\n3. Enter the amount.',
        'invalid_pair': 'Currency not supported. Available: ' + ', '.join(CURRENCIES),
        'back': 'Back'
    }
}

user_states = {}


def get_exchange_rate(base, target):
    url = f'https://v6.exchangerate-api.com/v6/{API_KEY}/pair/{base}/{target}'
    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            return response.json().get('conversion_rate')
    except:
        return None
    return None


def clear_pair(chat_id):
    if chat_id in user_states:
        user_states[chat_id] = {'lang': user_states[chat_id].get('lang', 'ru')}


def is_waiting_amount(chat_id):
    state = user_states.get(chat_id, {})
    return 'base' in state and 'target' in state


@bot.message_handler(commands=['start', 'convert'])
def start_cmd(message):
    clear_pair(message.chat.id)
    markup = types.InlineKeyboardMarkup()
    markup.add(
        types.InlineKeyboardButton("Русский 🇷🇺", callback_data="lang_ru"),
        types.InlineKeyboardButton("English 🇺🇸", callback_data="lang_en")
    )
    bot.send_message(message.chat.id, messages['en']['start'], reply_markup=markup)


@bot.message_handler(commands=['help'])
def help_command(message):
    lang = user_states.get(message.chat.id, {}).get('lang', 'ru')
    bot.send_message(message.chat.id, messages[lang]['help'], parse_mode='Markdown')


@bot.message_handler(func=lambda message: len(message.text.split()) == 2 and not is_waiting_amount(message.chat.id))
def handle_text_pair(message):
    lang = user_states.get(message.chat.id, {}).get('lang', 'ru')
    try:
        base, target = message.text.upper().split()
        if base in CURRENCIES and target in CURRENCIES:
            user_states[message.chat.id] = {'lang': lang, 'base': base, 'target': target}
            msg = bot.send_message(message.chat.id, messages[lang]['amount'])
            bot.register_next_step_handler(msg, process_amount)
        else:
            bot.send_message(message.chat.id, messages[lang]['invalid_pair'])
    except:
        bot.send_message(message.chat.id, messages[lang]['error'])

@bot.message_handler(func=lambda message: not is_waiting_amount(message.chat.id))
def handle_unknown_text(message):
    lang = user_states.get(message.chat.id, {}).get('lang', 'ru')
    bot.send_message(message.chat.id, messages[lang]['help'], parse_mode='Markdown')


@bot.callback_query_handler(func=lambda call: call.data.startswith('lang_'))
def set_language(call):
    lang = call.data.split('_')[1]
    user_states[call.message.chat.id] = {'lang': lang}
    show_base_menu(call.message, lang)


def show_base_menu(message, lang):
    markup = types.InlineKeyboardMarkup(row_width=3)
    buttons = [types.InlineKeyboardButton(curr, callback_data=f"base_{curr}") for curr in CURRENCIES]
    markup.add(*buttons)
    bot.edit_message_text(messages[lang]['base'], message.chat.id, message.message_id, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data == "back_to_base")
def back_to_base(call):
    lang = user_states.get(call.message.chat.id, {}).get('lang', 'ru')
    show_base_menu(call.message, lang)


@bot.callback_query_handler(func=lambda call: call.data.startswith('base_'))
def handle_base(call):
    lang = user_states.get(call.message.chat.id, {}).get('lang', 'ru')
    base = call.data.split('_')[1]
    user_states[call.message.chat.id]['base'] = base

    markup = types.InlineKeyboardMarkup(row_width=3)
    buttons = [types.InlineKeyboardButton(curr, callback_data=f"target_{curr}") for curr in CURRENCIES if curr != base]
    markup.add(*buttons)
    markup.add(types.InlineKeyboardButton(messages[lang]['back'], callback_data="back_to_base"))

    bot.edit_message_text(messages[lang]['target'].format(base), call.message.chat.id, call.message.message_id,
                          reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith('target_'))
def handle_target(call):
    lang = user_states.get(call.message.chat.id, {}).get('lang', 'ru')
    target = call.data.split('_')[1]
    user_states[call.message.chat.id]['target'] = target

    bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)

    msg = bot.send_message(call.message.chat.id, messages[lang]['amount'])
    bot.register_next_step_handler(msg, process_amount)


def process_amount(message):
    chat_id = message.chat.id
    state = user_states.get(chat_id)
    if not state or 'base' not in state or 'target' not in state:
        return

    lang = state.get('lang', 'ru')

    if message.text.startswith('/'):
        clear_pair(chat_id)
        bot.clear_step_handler_by_chat_id(chat_id)
        if message.text in ['/start', '/convert']:
            start_cmd(message)
        elif message.text == '/help':
            help_command(message)
        return

    try:
        amount = float(message.text.replace(',', '.'))
        rate = get_exchange_rate(state['base'], state['target'])
        if rate:
            res = amount * rate
            bot.send_message(chat_id, messages[lang]['result'].format(amount, state['base'], res, state['target']))
        else:
            bot.send_message(chat_id, messages[lang]['error'])
    except:
        bot.send_message(chat_id, messages[lang]['error'])
    finally:
        clear_pair(chat_id)


if __name__ == "__main__":
    print("Бот запущен...")
    bot.polling(none_stop=True)