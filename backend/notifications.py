
import requests
import logging
import time
import html
from datetime import datetime
from config import Config

logger = logging.getLogger(__name__)


def _safe(value):
    """Escape user/dynamic content to keep Telegram HTML parse stable."""
    return html.escape(str(value)) if value is not None else ""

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

            # Some messages can fail HTML parsing because of broker symbols/reasons.
            # Retry once without parse_mode for plain-text delivery.
            if response.status_code != 200 and "parse" in response.text.lower():
                fallback_payload = {
                    "chat_id": chat_id,
                    "text": message
                }
                logger.warning("Telegram HTML parse failed. Retrying without parse_mode.")
                response = requests.post(url, json=fallback_payload, timeout=10)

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
            f"<b>Symbol:</b> {_safe(trade.trading_symbol)}\n"
            f"<b>Action:</b> {direction}\n"
            f"<b>Price:</b> ₹{trade.entry_price:.2f}\n"
            f"<b>Qty:</b> {trade.quantity}\n\n"
            f"<b>Target:</b> ₹{trade.target:.2f}\n"
            f"<b>Stoploss:</b> ₹{trade.stop_loss:.2f}\n\n"
            f"<b>Analyst Note:</b> {_safe(trade.entry_reason)}\n"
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
            f"<b>Symbol:</b> {_safe(trade.trading_symbol)}\n"
            f"<b>Exit Price:</b> ₹{trade.exit_price:.2f}\n"
            f"<b>P&L:</b> ₹{pnl:.2f}\n"
            f"<b>Reason:</b> {_safe(trade.exit_reason)}\n\n"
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


def send_signal_alert(symbol, action, confidence, ltp, target, sl, reasons, is_paper=True):
    """Send signal/opportunity alert before order placement."""
    try:
        mode = "PAPER" if is_paper else "LIVE"
        msg = (
            f"<b>📡 SIGNAL ALERT ({mode})</b>\n\n"
            f"<b>Instrument:</b> {_safe(symbol)}\n"
            f"<b>Direction:</b> {_safe(action)}\n"
            f"<b>Confidence:</b> {confidence}/100\n"
            f"<b>LTP:</b> ₹{ltp:.2f}\n"
            f"<b>Target:</b> ₹{target:.2f}\n"
            f"<b>Stoploss:</b> ₹{sl:.2f}\n"
            f"<b>Reason:</b> {_safe(reasons)}"
        )
        send_telegram_message(msg)
    except Exception as e:
        logger.error(f"Error sending signal alert: {e}")


def send_target_revision_alert(trade, old_target, new_target, ltp, trigger_reason):
    """Send update when target is revised due to reversal/profit protection."""
    try:
        msg = (
            f"<b>🔁 TARGET REVISED</b>\n\n"
            f"<b>Symbol:</b> {_safe(trade.trading_symbol)}\n"
            f"<b>Old Target:</b> ₹{old_target:.2f}\n"
            f"<b>New Target:</b> ₹{new_target:.2f}\n"
            f"<b>Current LTP:</b> ₹{ltp:.2f}\n"
            f"<b>Reason:</b> {_safe(trigger_reason)}"
        )
        send_telegram_message(msg)
    except Exception as e:
        logger.error(f"Error sending target revision alert: {e}")
