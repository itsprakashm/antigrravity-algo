# QUICK REFERENCE: Understanding Buy/Sell in Options Trading

## 🎯 Key Concept

In **options buying strategy**, we ALWAYS execute **BUY orders**, regardless of market direction.

---

## 📊 The Correct Logic

| Market Direction | Strategy Signal | Option Type | Order Action | What We Store |
|-----------------|----------------|-------------|--------------|---------------|
| **Bullish (UP)** | `BUY` | **CE** (Call) | **BUY** CE | `side='BUY'`, `strategy_direction='BUY'` |
| **Bearish (DOWN)** | `SELL` | **PE** (Put) | **BUY** PE | `side='BUY'`, `strategy_direction='SELL'` |

---

## 🔑 Two Important Fields

### 1. `side` (Order Execution)
- **Always `'BUY'`** for options buying
- Represents the actual order placed with broker
- Never changes (we don't sell/write options)

### 2. `strategy_direction` (Market Signal)
- **`'BUY'`** = Bullish signal → Buy CE option
- **`'SELL'`** = Bearish signal → Buy PE option
- Used for exit logic (SL/Target direction)

---

## 💡 Example

**Scenario:** Market is falling (bearish)

```python
# Strategy generates signal
signal = 'SELL'  # Bearish

# System selects option
opt_type = 'PE'  # Put option (profits when market falls)

# Order execution
order_side = 'BUY'  # We BUY the put option

# Database storage
trade.side = 'BUY'                    # Actual order
trade.strategy_direction = 'SELL'     # Market signal
```

**Result:**
- We **BUY** a PE option
- If market falls, PE premium increases → Profit
- Exit logic uses `strategy_direction='SELL'` to know it's a bearish trade

---

## ❌ Common Confusion (OLD BUG)

**Before Fix:**
```python
trade.side = signal  # WRONG! Stored 'SELL' when we actually BUY PE
```

This created confusion:
- Database showed `side='SELL'`
- But we actually executed `BUY` order
- Exit logic got confused about direction

**After Fix:**
```python
trade.side = 'BUY'                    # Correct order action
trade.strategy_direction = signal     # Separate market signal
```

---

## 🎓 Remember

**In options buying:**
- We are **BUYERS** of options (CE or PE)
- We **NEVER** sell/write options
- The signal tells us **WHICH** option to buy, not **WHETHER** to buy or sell
- `BUY` signal → Buy CE (bullish bet)
- `SELL` signal → Buy PE (bearish bet)

---

## 📈 P&L Calculation

For **both** CE and PE buyers:
```
P&L = (Exit Premium - Entry Premium) × Quantity
```

- Premium increases → Profit ✅
- Premium decreases → Loss ❌

This is the same regardless of option type!
