
import requests
import logging
import time
from datetime import datetime
from config import Config

logger = logging.getLogger(__name__)

def send_telegram_message(message):
    """
    Sends a formatted message to the configured Telegram chat.
    Safe failure: Logs error but does not crash system.
    Includes retry logic with exponential backoff.
    """
    max_retries = 3
    retry_delay = 1  # seconds
    
    for attempt in range(max_retries):
        try:
            token = Config.TELEGRAM_BOT_TOKEN
            chat_id = Config.TELEGRAM_CHAT_ID
            
            if not token or not chat_id:
                logger.error("❌ Telegram Config Missing: Cannot send alert.")
                logger.error(f"   Token present: {bool(token)}, Chat ID present: {bool(chat_id)}")
                return False

            url = f"https://api.telegram.org/bot{token}/sendMessage"
            payload = {
                "chat_id": chat_id,
                "text": message,
                "parse_mode": "HTML" # Changed to HTML for better formatting reliability than Markdown
            }
            
            response = requests.post(url, json=payload, timeout=10)
            if response.status_code != 200:
                logger.error(f"Telegram Send Failed (Attempt {attempt+1}/{max_retries}): {response.text}")
                if attempt < max_retries - 1:
                    time.sleep(retry_delay * (2 ** attempt))  # Exponential backoff
                    continue
                return False
            else:
                logger.info(f"✅ Telegram Notification Sent (Attempt {attempt+1})")
                return True
                
        except Exception as e:
            logger.error(f"Telegram Error (Attempt {attempt+1}/{max_retries}): {e}")
            if attempt < max_retries - 1:
                time.sleep(retry_delay * (2 ** attempt))
                continue
            return False
    
    # All retries failed
    logger.critical(f"❌ Telegram notification FAILED after {max_retries} attempts: {message[:100]}")
    return False

def send_entry_alert(trade):
    """
    Sends ENTRY notification based on DB Trade Object.
    Constraint: Only call AFTER DB commit.
    """
    try:
        # Determine Option Details
        # Symbol format: NIFTY25JAN23500CE
        direction = "🟢 BUY (LONG)" if trade.side == 'BUY' else "🔴 SELL (SHORT)"
        type_emoji = "CALL" if "CE" in trade.trading_symbol else "PUT"
        
        msg = (
            f"<b>🚀 ALGO ENTRY: {type_emoji}</b>\n\n"
            f"<b>Symbol:</b> {trade.trading_symbol}\n"
            f"<b>Action:</b> {direction}\n"
            f"<b>Price:</b> ₹{trade.entry_price:.2f}\n"
            f"<b>Qty:</b> {trade.quantity}\n\n"
            f"<b>Target:</b> ₹{trade.target:.2f}\n"
            f"<b>Stoploss:</b> ₹{trade.stop_loss:.2f}\n\n"
            f"<b>Analyst Note:</b> {trade.entry_reason}\n"
            f"<i>Time: {trade.entry_time.strftime('%H:%M:%S')}</i>"
        )
        send_telegram_message(msg)
    except Exception as e:
        logger.error(f"Error formulating Entry Alert: {e}")

def send_exit_alert(trade):
    """
    Sends EXIT notification based on updated DB Trade Object.
    Constraint: Only call AFTER DB commit confirms exit.
    """
    try:
        if not trade.exit_price or not trade.entry_price:
            logger.warning("Attempted Exit Alert with missing prices.")
            return

        pnl = trade.pnl
        pnl_emoji = "🤑" if pnl > 0 else "🔻"
        per_msg = "PROFIT" if pnl > 0 else "LOSS"
        
        # Calculate holding duration
        duration_str = "N/A"
        if trade.entry_time and trade.exit_time:
            duration = trade.exit_time - trade.entry_time
            minutes = duration.total_seconds() / 60
            duration_str = f"{int(minutes)} min"
            
        msg = (
            f"<b>{pnl_emoji} ALGO EXIT: {per_msg}</b>\n\n"
            f"<b>Symbol:</b> {trade.trading_symbol}\n"
            f"<b>Exit Price:</b> ₹{trade.exit_price:.2f}\n"
            f"<b>P&L:</b> ₹{pnl:.2f}\n"
            f"<b>Reason:</b> {trade.exit_reason}\n\n"
            f"<b>Duration:</b> {duration_str}\n"
            f"<i>Time: {trade.exit_time.strftime('%H:%M:%S')}</i>"
        )
        send_telegram_message(msg)
    except Exception as e:
        logger.error(f"Error formulating Exit Alert: {e}")

def send_eod_report(stats):
    """
    Sends End of Day Summary Report.
    """
    try:
        net_emoji = "✅" if stats['net_pnl'] >= 0 else "❌"
        
        msg = (
            f"<b>📅 EOD SUMMARY REPORT: {stats['date']}</b>\n"
            f"------------------------------\n"
            f"<b>Total Trades:</b> {stats['total_trades']}\n"
            f"<b>Wins:</b> {stats['wins']} | <b>Losses:</b> {stats['losses']}\n"
            f"<b>Win Rate:</b> {stats['win_rate']}%\n"
            f"------------------------------\n"
            f"<b>GROSS P&L:</b> {net_emoji} ₹{stats['net_pnl']:.2f}\n"
            f"------------------------------\n"
            f"<i>Max Profit: ₹{stats['max_profit']:.2f}</i>\n"
            f"<i>Max Drawdown: ₹{stats['max_loss']:.2f}</i>"
        )
        send_telegram_message(msg)
    except Exception as e:
        logger.error(f"Error formulating EOD Alert: {e}")
