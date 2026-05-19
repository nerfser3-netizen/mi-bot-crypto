#!/usr/bin/env python3
"""
🤖 BOT DAY TRADING v5.0 — LONG/SHORT GANANCIAS GRANDES
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Timeframe principal: 4H (estructura) + 1H (entrada)
Objetivo: movimientos de 5% a 20%+ por operacion
R/R minimo: 1:2.5
Solo opera cuando hay confluencia FUERTE
"""

import requests
import time
from datetime import datetime

# ══════════════════════════════════════════════
#  ⚙️  CONFIGURACIÓN DAY TRADING
# ══════════════════════════════════════════════

TELEGRAM_TOKEN   = "8670122258:AAEcENpOvZTP6B3dkPAU-dXq2JiaPsPN3lg"
TELEGRAM_CHAT_ID = "1356754067"

COINS = [
    "SOLUSDT",  "XRPUSDT",  "ADAUSDT",  "ONDOUSDT",
    "AVAXUSDT", "LINKUSDT", "DOTUSDT",  "MATICUSDT",
    "LTCUSDT",  "ATOMUSDT", "NEARUSDT", "APTUSDT",
    "ARBUSDT",  "OPUSDT",   "INJUSDT",  "SUIUSDT",
    "INXUSDT",  "RNDRUSDT", "TRBUSDT",  "WLDUSDT", "KERNELUSDT", "ZECUSDT"
]

# ── Filtros DAY TRADING (movimientos grandes) ──
RR_MINIMO           = 2.5    # Ratio riesgo/beneficio minimo
TP_MINIMO_PCT       = 5.0    # TP1 debe ser minimo 5% de ganancia
TP_GRANDE_PCT       = 10.0   # TP2 objetivo de ganancia grande
PUNTOS_MINIMOS      = 7      # Confluencia alta para evitar falsas señales
VOLUMEN_MULT        = 2.5    # Volumen para confirmar movimiento
RSI_SOBREVENDIDO    = 30     # RSI sobrevendido
RSI_SOBRECOMPRADO   = 70     # RSI sobrecomprado
FUNDING_EXTREMO     = 0.03
EMA_CORTA           = 9
EMA_LARGA           = 21
MACD_RAPIDA         = 12
MACD_LENTA          = 26
MACD_SEÑAL          = 9
BB_PERIODO          = 20
BB_DESV             = 2.0
INTERVALO_CHEQUEO   = 300    # 5 minutos entre escaneos

# ══════════════════════════════════════════════
#  📡  TELEGRAM
# ══════════════════════════════════════════════

def enviar_telegram(mensaje):
    url  = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    data = {"chat_id": TELEGRAM_CHAT_ID, "text": mensaje, "parse_mode": "HTML"}
    try:
        requests.post(url, data=data, timeout=10)
        print(f"✅ Enviado: {mensaje[:60]}...")
    except Exception as e:
        print(f"❌ Error: {e}")

# ══════════════════════════════════════════════
#  📊  DATOS
# ══════════════════════════════════════════════

def obtener_ticker(symbol):
    try:
        r = requests.get(f"https://api.binance.com/api/v3/ticker/24hr?symbol={symbol}", timeout=10)
        d = r.json()
        return {
            "precio":     float(d["lastPrice"]),
            "cambio_24h": float(d["priceChangePercent"]),
            "alto_24h":   float(d["highPrice"]),
            "bajo_24h":   float(d["lowPrice"]),
            "volumen":    float(d["quoteVolume"]),
        }
    except:
        return None

def obtener_klines(symbol, intervalo="4h", limite=120):
    try:
        r    = requests.get(
            f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval={intervalo}&limit={limite}",
            timeout=10)
        data = r.json()
        return (
            [float(k[4]) for k in data],  # closes
            [float(k[5]) for k in data],  # volumes
            [float(k[2]) for k in data],  # highs
            [float(k[3]) for k in data],  # lows
            [float(k[1]) for k in data],  # opens
        )
    except:
        return None, None, None, None, None

def obtener_funding(symbol):
    try:
        r = requests.get(f"https://fapi.binance.com/fapi/v1/fundingRate?symbol={symbol}&limit=1", timeout=10)
        d = r.json()
        return float(d[0]["fundingRate"]) * 100 if d else None
    except:
        return None

# ══════════════════════════════════════════════
#  🧮  INDICADORES
# ══════════════════════════════════════════════

def ema(datos, periodo):
    if len(datos) < periodo: return []
    k   = 2 / (periodo + 1)
    out = [sum(datos[:periodo]) / periodo]
    for p in datos[periodo:]:
        out.append(p * k + out[-1] * (1 - k))
    return out

def calcular_rsi(closes, periodo=14):
    try:
        d  = [closes[i]-closes[i-1] for i in range(1, len(closes))]
        ag = sum(x if x>0 else 0 for x in d[:periodo]) / periodo
        ap = sum(-x if x<0 else 0 for x in d[:periodo]) / periodo
        for x in d[periodo:]:
            ag = (ag*(periodo-1) + (x if x>0 else 0)) / periodo
            ap = (ap*(periodo-1) + (-x if x<0 else 0)) / periodo
        return round(100-(100/(1+ag/ap)), 2) if ap else 100
    except:
        return None

def calcular_macd(closes):
    er = ema(closes, MACD_RAPIDA)
    el = ema(closes, MACD_LENTA)
    if len(er)<2 or len(el)<2: return None, None, None
    d  = len(er)-len(el); er = er[d:]
    ml = [er[i]-el[i] for i in range(len(el))]
    sl = ema(ml, MACD_SEÑAL)
    if len(sl)<2: return None, None, None
    d2 = len(ml)-len(sl); ma = ml[d2:]
    # Fuerza del MACD (histograma creciendo)
    hist_actual   = ma[-1] - sl[-1]
    hist_anterior = ma[-2] - sl[-2]
    if ma[-2]<sl[-2] and ma[-1]>sl[-1]:
        return "ALCISTA", round(ma[-1],6), round(sl[-1],6)
    if ma[-2]>sl[-2] and ma[-1]<sl[-1]:
        return "BAJISTA", round(ma[-1],6), round(sl[-1],6)
    # MACD ya cruzado pero histograma creciendo (momentum)
    if ma[-1]>sl[-1] and hist_actual>hist_anterior:
        return "MOMENTUM_ALCISTA", round(ma[-1],6), round(sl[-1],6)
    if ma[-1]<sl[-1] and hist_actual<hist_anterior:
        return "MOMENTUM_BAJISTA", round(ma[-1],6), round(sl[-1],6)
    return None, None, None

def calcular_bollinger(closes):
    if len(closes)<BB_PERIODO: return None, None, None
    v   = closes[-BB_PERIODO:]
    med = sum(v)/BB_PERIODO
    std = (sum((x-med)**2 for x in v)/BB_PERIODO)**0.5
    sup = med + BB_DESV*std
    inf = med - BB_DESV*std
    ancho_pct = ((sup-inf)/med)*100  # Ancho de bandas en %
    if closes[-1] < inf:   return "ABAJO",  round(inf,4), round(ancho_pct,2)
    if closes[-1] > sup:   return "ARRIBA", round(sup,4), round(ancho_pct,2)
    return None, None, round(ancho_pct,2)

def calcular_ema_cruce(closes):
    ec = ema(closes, EMA_CORTA)
    el = ema(closes, EMA_LARGA)
    if len(ec)<2 or len(el)<2: return None
    d  = len(ec)-len(el); ec = ec[d:]
    if ec[-2]<el[-2] and ec[-1]>el[-1]: return "GOLDEN"
    if ec[-2]>el[-2] and ec[-1]<el[-1]: return "DEATH"
    return None

def calcular_atr(highs, lows, closes, periodo=14):
    """Average True Range — mide volatilidad para SL dinamico"""
    tr = []
    for i in range(1, len(closes)):
        tr.append(max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i-1]),
            abs(lows[i]  - closes[i-1])
        ))
    if len(tr) < periodo: return None
    atr = sum(tr[-periodo:]) / periodo
    return round(atr, 6)

# ══════════════════════════════════════════════
#  🏗️  ESTRUCTURA DE MERCADO
# ══════════════════════════════════════════════

def detectar_pivotes(highs, lows, v=5):
    pa, pb = [], []
    for i in range(v, len(highs)-v):
        if highs[i]==max(highs[i-v:i+v+1]): pa.append((i, highs[i]))
        if lows[i] ==min(lows[i-v:i+v+1]):  pb.append((i, lows[i]))
    return pa, pb

def analizar_tendencia(pa, pb):
    if len(pa)<2 or len(pb)<2: return "INDEFINIDA", 0
    ua = [p[1] for p in pa[-4:]]
    ub = [p[1] for p in pb[-4:]]
    hh = sum(1 for i in range(1,len(ua)) if ua[i]>ua[i-1])
    hl = sum(1 for i in range(1,len(ub)) if ub[i]>ub[i-1])
    lh = sum(1 for i in range(1,len(ua)) if ua[i]<ua[i-1])
    ll = sum(1 for i in range(1,len(ub)) if ub[i]<ub[i-1])
    fuerza = (hh+hl) if (hh+hl)>(lh+ll) else (lh+ll)
    if hh>=2 and hl>=2: return "ALCISTA_FUERTE", fuerza
    if hh>=1 and hl>=1: return "ALCISTA", fuerza
    if lh>=2 and ll>=2: return "BAJISTA_FUERTE", fuerza
    if lh>=1 and ll>=1: return "BAJISTA", fuerza
    return "LATERAL", 0

def detectar_niveles(highs, lows, closes, tol=0.012):
    """Detecta soportes y resistencias con zonas amplias para day trading"""
    niveles = []
    for i in range(5, len(highs)-5):
        if highs[i]>=max(highs[i-5:i]) and highs[i]>=max(highs[i+1:i+6]):
            niveles.append(("R", highs[i]))
        if lows[i] <=min(lows[i-5:i])  and lows[i] <=min(lows[i+1:i+6]):
            niveles.append(("S", lows[i]))
    agrup = []
    usados = set()
    for i,(ti,ni) in enumerate(niveles):
        if i in usados: continue
        g = [ni]
        for j,(tj,nj) in enumerate(niveles):
            if j!=i and j not in usados and abs(ni-nj)/ni<tol:
                g.append(nj); usados.add(j)
        agrup.append((ti, round(sum(g)/len(g),4), len(g)))
        usados.add(i)
    agrup.sort(key=lambda x: x[2], reverse=True)
    precio = closes[-1]
    S = [(t,n,f) for t,n,f in agrup if n<precio and t=="S"][:4]
    R = [(t,n,f) for t,n,f in agrup if n>precio and t=="R"][:4]
    return S, R

def detectar_liquidez(highs, lows, tol=0.004):
    liq = []
    for i in range(len(highs)-8, len(highs)):
        for j in range(max(0,i-30), i-3):
            if abs(highs[i]-highs[j])/highs[j]<tol:
                liq.append(("BUY SIDE 🔼", round(highs[i]*1.003,4))); break
    for i in range(len(lows)-8, len(lows)):
        for j in range(max(0,i-30), i-3):
            if abs(lows[i]-lows[j])/lows[j]<tol:
                liq.append(("SELL SIDE 🔽", round(lows[i]*0.997,4))); break
    return liq[:4]

def detectar_bos(closes, pa, pb):
    señales = []
    if not pa or not pb: return señales
    precio = closes[-1]
    if len(pa)>=2:
        ua, pa2 = pa[-1][1], pa[-2][1]
        if precio>ua and ua>pa2:  señales.append(("BOS_ALCISTA",  ua))
        if precio>ua and ua<pa2:  señales.append(("CHOCH_ALCISTA", ua))
    if len(pb)>=2:
        ub, pb2 = pb[-1][1], pb[-2][1]
        if precio<ub and ub<pb2:  señales.append(("BOS_BAJISTA",  ub))
        if precio<ub and ub>pb2:  señales.append(("CHOCH_BAJISTA", ub))
    return señales

def detectar_fvg(opens, closes, highs, lows):
    """
    Fair Value Gap — gaps de precio que el mercado tiende a rellenar
    Son zonas de alta probabilidad para day trading
    """
    fvgs = []
    for i in range(2, len(closes)):
        # FVG alcista: low[i] > high[i-2]
        if lows[i] > highs[i-2]:
            gap_pct = ((lows[i] - highs[i-2]) / highs[i-2]) * 100
            if gap_pct > 0.3:  # Gap significativo
                fvgs.append(("FVG_ALCISTA", round(highs[i-2],4), round(lows[i],4), round(gap_pct,2)))
        # FVG bajista: high[i] < low[i-2]
        if highs[i] < lows[i-2]:
            gap_pct = ((lows[i-2] - highs[i]) / highs[i]) * 100
            if gap_pct > 0.3:
                fvgs.append(("FVG_BAJISTA", round(highs[i],4), round(lows[i-2],4), round(gap_pct,2)))
    return fvgs[-3:] if fvgs else []

# ══════════════════════════════════════════════
#  🎯  SISTEMA DE PUNTUACIÓN DAY TRADING
# ══════════════════════════════════════════════

def puntuar(tend, tend_fuerza, rsi_v, macd_v, bb_v, ema_v,
            bos_v, funding_v, sop, res, precio, vol_mult, fvgs):

    lp, sp = [], []

    # TENDENCIA (peso maximo — lo mas importante)
    if tend == "ALCISTA_FUERTE":
        lp.append(("Tendencia ALCISTA FUERTE (HH/HL x2+)", 4))
    elif tend == "ALCISTA":
        lp.append(("Tendencia alcista (HH/HL)", 3))
    elif tend == "BAJISTA_FUERTE":
        sp.append(("Tendencia BAJISTA FUERTE (LH/LL x2+)", 4))
    elif tend == "BAJISTA":
        sp.append(("Tendencia bajista (LH/LL)", 3))

    # BOS / CHOCH (estructura rota = movimiento grande)
    for b in bos_v:
        if b[0] == "BOS_ALCISTA":
            lp.append((f"BOS alcista — estructura rota en ${b[1]:,.3f}", 3))
        elif b[0] == "CHOCH_ALCISTA":
            lp.append((f"CHoCH alcista — posible reversal en ${b[1]:,.3f}", 2))
        elif b[0] == "BOS_BAJISTA":
            sp.append((f"BOS bajista — estructura rota en ${b[1]:,.3f}", 3))
        elif b[0] == "CHOCH_BAJISTA":
            sp.append((f"CHoCH bajista — posible reversal en ${b[1]:,.3f}", 2))

    # SOPORTE / RESISTENCIA (precio en zona clave)
    if sop:
        dist_s = abs(precio - sop[0][1]) / precio * 100
        if dist_s < 1.5:
            lp.append((f"Precio en soporte fuerte ${sop[0][1]:,.4f} ({dist_s:.1f}% abajo)", 3))
        elif dist_s < 3.0:
            lp.append((f"Cerca de soporte ${sop[0][1]:,.4f} ({dist_s:.1f}%)", 1))
    if res:
        dist_r = abs(res[0][1] - precio) / precio * 100
        if dist_r < 1.5:
            sp.append((f"Precio en resistencia fuerte ${res[0][1]:,.4f} ({dist_r:.1f}% arriba)", 3))
        elif dist_r < 3.0:
            sp.append((f"Cerca de resistencia ${res[0][1]:,.4f} ({dist_r:.1f}%)", 1))

    # RSI (extremos = rebotes grandes)
    if rsi_v:
        if rsi_v <= RSI_SOBREVENDIDO:
            lp.append((f"RSI sobrevendido ({rsi_v}) — rebote probable", 2))
        elif rsi_v <= 40:
            lp.append((f"RSI debil ({rsi_v}) — zona de acumulacion", 1))
        elif rsi_v >= RSI_SOBRECOMPRADO:
            sp.append((f"RSI sobrecomprado ({rsi_v}) — caida probable", 2))
        elif rsi_v >= 60:
            sp.append((f"RSI fuerte ({rsi_v}) — zona de distribucion", 1))

    # MACD (momentum = fuerza del movimiento)
    if macd_v == "ALCISTA":
        lp.append(("MACD cruce alcista — nuevo impulso", 2))
    elif macd_v == "MOMENTUM_ALCISTA":
        lp.append(("MACD momentum alcista creciendo", 1))
    elif macd_v == "BAJISTA":
        sp.append(("MACD cruce bajista — nuevo impulso", 2))
    elif macd_v == "MOMENTUM_BAJISTA":
        sp.append(("MACD momentum bajista creciendo", 1))

    # BOLLINGER
    if bb_v == "ABAJO":
        lp.append(("Precio bajo banda Bollinger — expansion probable", 2))
    elif bb_v == "ARRIBA":
        sp.append(("Precio sobre banda Bollinger — correccion probable", 2))

    # EMA CRUCE
    if ema_v == "GOLDEN":
        lp.append(("Golden Cross EMA9/21 — señal fuerte", 2))
    elif ema_v == "DEATH":
        sp.append(("Death Cross EMA9/21 — señal fuerte", 2))

    # VOLUMEN (confirma el movimiento)
    if vol_mult >= 3.0:
        lp.append((f"Volumen muy alto {vol_mult:.1f}x — movimiento confirmado", 2))
        sp.append((f"Volumen muy alto {vol_mult:.1f}x — movimiento confirmado", 2))
    elif vol_mult >= VOLUMEN_MULT:
        lp.append((f"Volumen alto {vol_mult:.1f}x promedio", 1))
        sp.append((f"Volumen alto {vol_mult:.1f}x promedio", 1))

    # FVG (imanes de precio)
    for fvg in fvgs[-2:]:
        if fvg[0] == "FVG_ALCISTA":
            lp.append((f"FVG alcista entre ${fvg[1]:,.4f}-${fvg[2]:,.4f}", 1))
        elif fvg[0] == "FVG_BAJISTA":
            sp.append((f"FVG bajista entre ${fvg[1]:,.4f}-${fvg[2]:,.4f}", 1))

    # FUNDING
    if funding_v is not None:
        if funding_v < -FUNDING_EXTREMO:
            lp.append((f"Funding negativo {funding_v:+.3f}% — shorts atrapados", 2))
        elif funding_v > FUNDING_EXTREMO:
            sp.append((f"Funding positivo {funding_v:+.3f}% — longs atrapados", 2))

    tl = sum(p for _,p in lp)
    ts = sum(p for _,p in sp)
    return lp, sp, tl, ts

# ══════════════════════════════════════════════
#  💰  CALCULAR TARGETS DAY TRADING
# ══════════════════════════════════════════════

def calcular_targets(es_long, precio, sop, res, atr_v, fvgs):
    """
    Calcula TP y SL para movimientos grandes (day trading)
    Basado en estructura + ATR + liquidez
    """
    atr = atr_v if atr_v else precio * 0.02

    if es_long:
        # SL debajo del soporte mas cercano o 1.5x ATR
        if sop:
            sl = min(sop[0][1], precio - atr * 1.5)
        else:
            sl = precio - atr * 1.5

        # TP1: primera resistencia o minimo 5%
        if res and ((res[0][1]-precio)/precio*100) >= TP_MINIMO_PCT:
            tp1 = res[0][1]
        else:
            tp1 = precio * (1 + TP_MINIMO_PCT/100)

        # TP2: segunda resistencia o 10%+
        if len(res)>1 and ((res[1][1]-precio)/precio*100) >= TP_GRANDE_PCT:
            tp2 = res[1][1]
        else:
            tp2 = precio * (1 + TP_GRANDE_PCT/100)

        # TP3: objetivo ambicioso 15-20%
        if len(res)>2:
            tp3 = res[2][1]
        else:
            tp3 = precio * 1.18

    else:
        # SL encima de la resistencia mas cercana o 1.5x ATR
        if res:
            sl = max(res[0][1], precio + atr * 1.5)
        else:
            sl = precio + atr * 1.5

        # TP1: primer soporte o minimo 5%
        if sop and ((precio-sop[0][1])/precio*100) >= TP_MINIMO_PCT:
            tp1 = sop[0][1]
        else:
            tp1 = precio * (1 - TP_MINIMO_PCT/100)

        # TP2: segundo soporte o 10%+
        if len(sop)>1 and ((precio-sop[1][1])/precio*100) >= TP_GRANDE_PCT:
            tp2 = sop[1][1]
        else:
            tp2 = precio * (1 - TP_GRANDE_PCT/100)

        # TP3: objetivo ambicioso
        if len(sop)>2:
            tp3 = sop[2][1]
        else:
            tp3 = precio * 0.82

    rr1 = round(abs(tp1-precio)/abs(sl-precio), 2) if abs(sl-precio)>0 else 0
    rr2 = round(abs(tp2-precio)/abs(sl-precio), 2) if abs(sl-precio)>0 else 0

    return round(sl,4), round(tp1,4), round(tp2,4), round(tp3,4), rr1, rr2

# ══════════════════════════════════════════════
#  🔍  ANÁLISIS PRINCIPAL
# ══════════════════════════════════════════════

def analizar_coin(symbol):
    nombre = symbol.replace("USDT","")
    ticker = obtener_ticker(symbol)

    # Datos en 4H para estructura
    c4,v4,h4,l4,o4 = obtener_klines(symbol, "4h", 120)
    # Datos en 1H para indicadores
    c1,v1,h1,l1,o1 = obtener_klines(symbol, "1h", 100)

    if not ticker or not c4 or not c1: return None

    precio = ticker["precio"]

    # ── ESTRUCTURA 4H ──
    pa, pb       = detectar_pivotes(h4, l4)
    tend, t_fuerza = analizar_tendencia(pa, pb)
    sop, res     = detectar_niveles(h4, l4, c4)
    liq          = detectar_liquidez(h4, l4)
    bos          = detectar_bos(c4, pa, pb)
    fvgs         = detectar_fvg(o4, c4, h4, l4)
    atr_v        = calcular_atr(h4, l4, c4)

    # ── INDICADORES 1H ──
    rsi_v        = calcular_rsi(c1)
    macd_v,_,_   = calcular_macd(c1)
    bb_v,_,bb_ancho = calcular_bollinger(c1)
    ema_v        = calcular_ema_cruce(c1)
    funding_v    = obtener_funding(symbol)

    # ── VOLUMEN ──
    vol_mult = 0
    if v1 and len(v1)>=20:
        vol_prom = sum(v1[-20:-1])/19
        vol_mult = round(v1[-1]/vol_prom, 2) if vol_prom>0 else 0

    # ── PUNTUACION ──
    lp,sp,tl,ts = puntuar(tend, t_fuerza, rsi_v, macd_v, bb_v,
                           ema_v, bos, funding_v, sop, res,
                           precio, vol_mult, fvgs)

    max_pts   = max(tl, ts)
    es_long   = tl > ts
    conflicto = abs(tl-ts) <= 2

    # Filtros estrictos para day trading
    if max_pts < PUNTOS_MINIMOS: return None
    if conflicto:                return None

    # ── TARGETS ──
    sl,tp1,tp2,tp3,rr1,rr2 = calcular_targets(es_long, precio, sop, res, atr_v, fvgs)

    # Filtro: TP1 debe ser minimo 5% de ganancia
    ganancia_tp1 = abs(tp1-precio)/precio*100
    if ganancia_tp1 < TP_MINIMO_PCT: return None

    # Filtro: R/R minimo 2.5
    if rr1 < RR_MINIMO: return None

    # ── CALIDAD ──
    if max_pts >= 12:   calidad = "🔥🔥 SEÑAL PERFECTA"
    elif max_pts >= 10: calidad = "🔥 EXCELENTE"
    elif max_pts >= 8:  calidad = "⭐⭐⭐ MUY BUENA"
    else:               calidad = "⭐⭐ BUENA"

    tend_txt = {
        "ALCISTA_FUERTE": "ALCISTA FUERTE ⬆️⬆️ (HH/HL x2+)",
        "ALCISTA":        "ALCISTA ⬆️ (HH/HL)",
        "BAJISTA_FUERTE": "BAJISTA FUERTE ⬇️⬇️ (LH/LL x2+)",
        "BAJISTA":        "BAJISTA ⬇️ (LH/LL)",
        "LATERAL":        "LATERAL ↔️",
    }.get(tend, tend)

    accion = "✅ LONG 🟢" if es_long else "✅ SHORT 🔴"
    emoji  = "🟢" if es_long else "🔴"

    pct_tp1 = ((tp1-precio)/precio)*100
    pct_tp2 = ((tp2-precio)/precio)*100
    pct_tp3 = ((tp3-precio)/precio)*100
    pct_sl  = ((sl-precio)/precio)*100

    # ══ MENSAJE ══
    msg  = f"\n{'='*28}\n"
    msg += f"{emoji} <b>DAY TRADE — {nombre} — {accion}</b>\n"
    msg += f"{'='*28}\n"
    msg += f"💰 Precio: <b>${precio:,.5f}</b>\n"
    msg += f"📊 Calidad: <b>{calidad}</b> ({max_pts} pts)\n"
    msg += f"   🟢 Long: {tl}pts  |  🔴 Short: {ts}pts\n\n"

    # ESTRUCTURA
    msg += f"🏗 <b>ESTRUCTURA 4H</b>\n"
    msg += f"   📈 Tendencia: {tend_txt}\n"
    pa_r = [p[1] for p in pa[-3:]]
    pb_r = [p[1] for p in pb[-3:]]
    if pa_r: msg += f"   Maximos: {' → '.join([f'${x:,.3f}' for x in pa_r])}\n"
    if pb_r: msg += f"   Minimos: {' → '.join([f'${x:,.3f}' for x in pb_r])}\n"
    for b in bos:
        ico = "🔨" if "BOS" in b[0] else "🔄"
        msg += f"   {ico} {b[0].replace('_',' ')}: ${b[1]:,.4f}\n"

    # NIVELES
    msg += f"\n📍 <b>NIVELES CLAVE</b>\n"
    for _,n,f in res[:2]: msg += f"   🔴 Resistencia ${n:,.4f} ({f}x)\n"
    for _,n,f in sop[:2]: msg += f"   🟢 Soporte     ${n:,.4f} ({f}x)\n"

    # LIQUIDEZ
    if liq:
        msg += f"\n💧 <b>LIQUIDEZ</b>\n"
        for tl_,nl_ in liq[:2]: msg += f"   {tl_}: ${nl_:,.4f}\n"

    # FVG
    fvg_relevantes = [f for f in fvgs if
                      (es_long and f[0]=="FVG_ALCISTA") or
                      (not es_long and f[0]=="FVG_BAJISTA")]
    if fvg_relevantes:
        msg += f"\n🧲 <b>FAIR VALUE GAPS</b>\n"
        for f in fvg_relevantes[-2:]:
            msg += f"   {f[0].replace('_',' ')}: ${f[1]:,.4f} — ${f[2]:,.4f}\n"

    # INDICADORES
    msg += f"\n📈 <b>CONFIRMACIONES 1H</b>\n"
    if rsi_v:    msg += f"   RSI: {rsi_v}\n"
    if macd_v:   msg += f"   MACD: {macd_v.replace('_',' ')}\n"
    if bb_v:     msg += f"   Bollinger: ruptura {bb_v}\n"
    if ema_v:    msg += f"   EMA: {ema_v} CROSS\n"
    if vol_mult: msg += f"   Volumen: {vol_mult}x promedio\n"
    if funding_v is not None: msg += f"   Funding: {funding_v:+.4f}%\n"

    # RAZONES
    pts_activos = lp if es_long else sp
    msg += f"\n✅ <b>POR QUE {'LONG' if es_long else 'SHORT'}</b>\n"
    for razon,pts in pts_activos:
        msg += f"   +{pts}pt {razon}\n"

    # PLAN
    msg += f"\n{'─'*28}\n"
    msg += f"🎯 <b>PLAN DAY TRADE</b>\n"
    msg += f"{'─'*28}\n"
    msg += f"   📌 Entrada:  <b>${precio:,.5f}</b>\n"
    msg += f"   🥇 TP1:     <b>${tp1:,.5f}</b>  ({pct_tp1:+.1f}%)\n"
    msg += f"   🥈 TP2:     <b>${tp2:,.5f}</b>  ({pct_tp2:+.1f}%)\n"
    msg += f"   🏆 TP3:     <b>${tp3:,.5f}</b>  ({pct_tp3:+.1f}%)\n"
    msg += f"   🛑 SL:      <b>${sl:,.5f}</b>  ({pct_sl:+.1f}%)\n"
    msg += f"   📐 R/R TP1: <b>1:{rr1}</b>\n"
    msg += f"   📐 R/R TP2: <b>1:{rr2}</b>\n"

    # Consejo de gestion
    msg += f"\n💡 <b>GESTION</b>\n"
    msg += f"   • Cierra 40% en TP1\n"
    msg += f"   • Cierra 40% en TP2\n"
    msg += f"   • Deja 20% correr a TP3\n"
    msg += f"   • Mueve SL a entrada al llegar TP1\n"

    if rr2 >= 4:
        msg += f"\n🔥🔥 R/R EXCEPCIONAL 1:{rr2} — operacion de alta calidad!"
    elif rr2 >= 3:
        msg += f"\n🔥 Excelente R/R 1:{rr2}"

    msg += f"\n\n🕐 {datetime.now().strftime('%d/%m %H:%M')} UTC\n"
    msg += f"⚠️ No es consejo financiero. Opera con riesgo controlado."
    return msg

# ══════════════════════════════════════════════
#  🚀  LOOP PRINCIPAL
# ══════════════════════════════════════════════

def main():
    print("🤖 Bot DAY TRADING v5.0 iniciado")
    print(f"📡 {len(COINS)} altcoins | cada {INTERVALO_CHEQUEO//60} min")
    print(f"🎯 TP minimo: {TP_MINIMO_PCT}% | R/R minimo: 1:{RR_MINIMO}")
    print(f"⭐ Confluencia minima: {PUNTOS_MINIMOS} puntos")
    print("─"*50)

    enviar_telegram(
        f"🤖 <b>Bot DAY TRADING v5.0 Activado</b>\n\n"
        f"📡 {len(COINS)} altcoins monitoreadas\n"
        f"⏱ Escaneo cada {INTERVALO_CHEQUEO//60} minutos\n\n"
        f"<b>Filtros estrictos:</b>\n"
        f"✅ TP minimo: {TP_MINIMO_PCT}%\n"
        f"✅ R/R minimo: 1:{RR_MINIMO}\n"
        f"✅ Confluencia: {PUNTOS_MINIMOS}+ puntos\n"
        f"✅ Sin señales contradictorias\n\n"
        f"<b>Analisis por operacion:</b>\n"
        f"🏗 Estructura HH/HL — LH/LL\n"
        f"🔨 BOS + CHoCH\n"
        f"📍 Soportes y Resistencias\n"
        f"💧 Liquidez + FVG\n"
        f"📈 RSI + MACD + Bollinger + EMA + ATR\n"
        f"💰 Funding Rate + Volumen\n"
        f"🎯 TP1 + TP2 + TP3 + SL automaticos\n\n"
        f"Solo enviare señales de <b>alta calidad</b> 🔥"
    )

    while True:
        print(f"\n⏰ {datetime.now().strftime('%H:%M:%S')} — Escaneando {len(COINS)} coins...")
        señales = 0

        for symbol in COINS:
            print(f"   {symbol}...", end="\r")
            try:
                msg = analizar_coin(symbol)
                if msg:
                    enviar_telegram(msg)
                    señales += 1
                    time.sleep(3)
            except Exception as e:
                print(f"   ❌ Error {symbol}: {e}")
            time.sleep(0.6)

        if señales == 0:
            print(f"✅ Sin señales de calidad. Esperando mejores setups...")
        else:
            print(f"🚨 {señales} señales de day trade enviadas!")

        print(f"⏳ Proximo escaneo en {INTERVALO_CHEQUEO//60} minutos...")
        time.sleep(INTERVALO_CHEQUEO)

if __name__ == "__main__":
    main()
