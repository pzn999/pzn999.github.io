import requests

from config_loader import load_config


import math

config = load_config()

# =====================================================
# CONFIGURAZIONE SIMBOLI
# =====================================================

SYMBOL_CONFIG = config["symbol_config"]

def get_rates():
    url = "https://api.frankfurter.dev/v1/latest?base=USD"

    response = requests.get(url)
    response.raise_for_status()

    data = response.json()

    return data["rates"]

FOREX_RATES = get_rates()
print(f"FOREX_RATES: {FOREX_RATES}")

# =====================================================
# VALIDAZIONE
# =====================================================

def validate(signal):

    required = [
        "symbol",
        "side",
        "order_type",
        "entry",
        "sl"
    ]

    for field in required:

        if signal.get(field) is None:
            raise Exception(f"Missing field: {field}")

    symbol = signal["symbol"]

    if symbol not in SYMBOL_CONFIG:
        raise Exception(f"Invalid symbol: {symbol}")


# =====================================================
# CALCOLO
# =====================================================

def calculate(signal, risk):
    
    validate(signal)

    symbol = signal["symbol"]

    cfg = SYMBOL_CONFIG[symbol]

    units = cfg["UnitsPerLot"]

    pips_per_price = cfg["PipsPerPrice"]
 #   USD_conversion serve a fare in modo che il calcolo del rischio sia corretto anche per simboli che non sono in USD. Ad esempio, se il simbolo è EURAUD, il rischio deve essere calcolato in USD, quindi bisogna convertire l'importo in AUD in USD usando il tasso di cambio corrente.

    if cfg["type"]  == "forex":
        USD_conversion = FOREX_RATES.get(symbol[-3:], 1)
        print(f"calculate - forex - symbol: {symbol} - currency: {symbol[-3:]} - USD_conversion: {USD_conversion}")
    elif cfg["type"] == "uk_indices":
        print(f"FOREX_RATES.get('GBP'): {FOREX_RATES.get('GBP')}")
        USD_conversion = FOREX_RATES.get("GBP", 1)
    elif cfg["type"] == "eu_indices":
        USD_conversion = FOREX_RATES.get("EUR", 1)
    else:
        USD_conversion = 1  

    print(f"calculate - symbol: {symbol} - units: {units} - pips_per_price: {pips_per_price} - USD_conversion: {USD_conversion}")

    entry = float(signal["entry"])
    sl = float(signal["sl"])

    distance = abs(entry - sl)

    if distance <= 0:
        raise Exception("SL and Entry are identical.")
        
    lots = round(
        risk  * USD_conversion / (distance * units),
        2
    )
    
    print(f" calculate - risk: {risk} - distance: {distance} - units: {units} - lots: {lots}")


    # almeno 0.01
    lots = max(0.01, lots)
    
    if signal["tp1"] is None:

        if signal["side"] == "BUY":
            
            signal["tp1"] = round(entry + distance, 5)
            
        else:
            signal["tp1"] = round(entry - distance,5)
            print(f" SELL tp1 calcolato=",signal["tp1"])

    # -----------------------------
    # BE Pips
    # -----------------------------

    if signal["be"] is not None:

        be_pips = abs(entry - signal["be"]) * pips_per_price

    else:

        be_pips = abs(entry - signal["tp1"]) * pips_per_price

    # -----------------------------
    # TP LOTS
    # -----------------------------

    if signal["tp3"] is None:

#        tp_lots = round(lots / 2, 2)
        tp_lots = round(lots * config["tp1_partial"], 2)
        

    else:

        tp_lots = round(lots / 3, 2)

    result = signal.copy()

    result["distance"] = round(distance, 5)

    result["lots"] = round(lots, 2)

    result["tp_lots"] = round(tp_lots, 2)

    result["bepips"] = int(be_pips)

    return result