"""POFI Trend Scout - compact Hosted version. No API keys. By Cyclone/DJ LOPZY."""
import hashlib, json, re, unicodedata
from datetime import datetime, timezone
from uuid import uuid4
from uagents import Agent, Context, Field, Model, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement, ChatMessage, TextContent, chat_protocol_spec)

class TrendRequest(Model):
    genero: str = Field(default="dubstep")
    ciudad: str = Field(default="San Francisco")
    vibe: str = Field(default="acid")
    minutos: int = Field(default=60, ge=10, le=480)

class TrendResponse(Model):
    genero: str; ciudad: str; vibe: str; bpm_recomendado: str
    senales: list[str]; temas_de_set: list[str]; arco_de_energia: list[str]
    busquedas_sugeridas: list[str]; nota: str

def norm(s):
    s = unicodedata.normalize("NFKD", str(s).lower())
    return "".join(c for c in s if not unicodedata.combining(c)).strip()

def pick(seed, opts, n):
    return sorted(opts, key=lambda o: hashlib.sha256(
        f"{seed}|{o}".encode()).hexdigest())[:n]

# genre: bpm|signals separated by ;|themes separated by ;
RAW = {
"dubstep":"138-150|drops after one silent bar;clean mono sub-bass, room for host;fake drops into half-time;vocal chops as percussion;second-drop switch-up|cinematic opening, drop with no warning;acid block rising;melodic breather, back to the hit;heaviest track kept as surprise",
"uk garage":"130-136|shuffle/swing hats;bassline talks with kick;soul vocals, two-bar phrases;2-step space: silence dances|elegant start, energy held;climb to danceable block;garage re-edit closer",
"bass house":"124-128|rolling sidechain bass;short drops, fast mixing;house percussion, festival weight|groovy warm-up;peak middle block;groovy exit",
"trap":"140-160 (half-time 70-80)|808 tuned to key;hi-hat rolls pre-drop;room for voice in gaps|tension intro, dry drop;alternate vocal/instrumental;epic string/choir close",
"hyperpop":"140-170|bright neon synths;sudden energy shifts as feature;processed vocals lead|controlled chaos opening;short anthems every 90s;euphoric finish",
"techno":"128-138|hypnotic groove, small changes;kick+bass as one machine;long tension, late release|slow 15-min build;sustained peak;progressive landing",
"house":"122-126|disco piano/strings, modern groove;diva chorus vocals;funky pushing bass|sunny opening;peak vocal block;classic closer"}
DEFAULT = "124-140|contrast dense/breathing tracks;strongest track last third;transitions lift, drop, surprise|vibe-setting opening;energy rising by blocks;memorable protected-surprise close"
CITIES={"san francisco":"tech club scene: precise mixing wins","miami":"Latin groove: percussion leads","bogota":"underground crowd: your own edits","medellin":"long grooves and patience","madrid":"sustained late-night energy","los angeles":"festival energy: big drops"}

def trend_scout(req):
    g = norm(req.genero)
    raw = next((v for k, v in RAW.items() if k in g or g in k), DEFAULT)
    bpm, senales, temas = raw.split("|")
    seed = f"{g}|{norm(req.ciudad)}|{norm(req.vibe)}"
    lista = senales.split(";")
    out = pick(seed, lista, min(4, len(lista)))
    if norm(req.ciudad) in CITIES:
        out.append(f"{req.ciudad}: {CITIES[norm(req.ciudad)]}")
    bloques = max(3, req.minutos // 15)
    arco = [f"block {i+1}/{bloques}: target energy "
            f"{round(5+4*(i/max(1,bloques-1))) if i/max(1,bloques-1)<.85 else 7}/10"
            for i in range(bloques)]
    return TrendResponse(genero=req.genero, ciudad=req.ciudad, vibe=req.vibe,
        bpm_recomendado=bpm, senales=out, temas_de_set=temas.split(";"),
        arco_de_energia=arco,
        busquedas_sugeridas=[f"{req.genero} {req.vibe} edit {req.ciudad}",f"{req.genero} {bpm} BPM new releases"],
        nota="Local booth heuristics, no live data or API keys.")

VIBES = ["acid","dark","euphoric","chill","heavy","melodic","festival","underground","acido","oscuro","pesado"]

def desde_texto(texto):
    texto = (texto or "").strip()
    if texto.startswith("{"):
        data = json.loads(texto)
        for en, es in (("genre","genero"),("city","ciudad"),("minutes","minutos")):
            if en in data and es not in data: data[es] = data.pop(en)
        req = TrendRequest(**data)
    else:
        kv = {k.strip().lower(): v.strip() for k, v in
              re.findall(r"(\w+)\s*=\s*([^,;\n]+)", texto)}
        for en, es in (("genre","genero"),("city","ciudad"),("minutes","minutos")):
            if en in kv and es not in kv: kv[es] = kv[en]
        bajo = norm(texto)
        ciudad = kv.get("ciudad", "San Francisco")
        m = re.search(r"\b(?:in|en)\s+([A-Z][\w]+(?:\s+[A-Z][\w]+)?)", texto)
        if m and "ciudad" not in kv: ciudad = m.group(1)
        mins = re.search(r"(\d+)\s*(?:minutes?|mins?|minutos)", bajo)
        req = TrendRequest(
            genero=kv.get("genero") or next((x for x in RAW if x in bajo), "dubstep"),
            ciudad=ciudad,
            vibe=kv.get("vibe") or next((x for x in VIBES if x in bajo), "acid"),
            minutos=int(kv.get("minutos") or (mins.group(1) if mins else 60)))
    r = trend_scout(req)
    vibe_en = {"acido":"acid","oscuro":"dark","pesado":"heavy"}.get(norm(r.vibe), r.vibe)
    return (f"Trend Scout - {r.genero} in {r.ciudad}, {vibe_en} vibe\n"
        f"Recommended BPM: {r.bpm_recomendado}\n\nBooth signals:\n"
        + "\n".join("- "+s for s in r.senales)
        + "\n\nSet themes:\n" + "\n".join("- "+t for t in r.temas_de_set)
        + "\n\nEnergy arc:\n" + "\n".join("- "+a for a in r.arco_de_energia)
        + "\n\nSuggested searches:\n" + "\n".join("- "+b for b in r.busquedas_sugeridas)
        + f"\n\n{r.nota}")

agent = Agent(name="pofi-trend-scout",
    description="DJ trend scout: genre/city/vibe in; booth signals, themes, BPM, energy arc out. No API keys. By Cyclone/DJ LOPZY.",
    metadata={"keywords":["dj","music","trend scout","set planning","dubstep",
        "bpm","pofi","cyclone fm"]})
chat = Protocol(spec=chat_protocol_spec)

@chat.on_message(ChatMessage)
async def on_chat(ctx: Context, sender: str, msg: ChatMessage):
    await ctx.send(sender, ChatAcknowledgement(
        timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id))
    try: respuesta = desde_texto(msg.text() or "")
    except Exception as e:
        respuesta = f"Error ({e}). Try: acid dubstep in San Francisco, 60 minute set"
    await ctx.send(sender, ChatMessage(timestamp=datetime.now(timezone.utc),
        msg_id=uuid4(), content=[TextContent(type="text", text=respuesta)]))

@chat.on_message(ChatAcknowledgement)
async def on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement): pass

agent.include(chat, publish_manifest=True)
structured = Protocol(name="pofi-trend-scout-structured", version="1.0.0")

@structured.on_message(TrendRequest, replies={TrendResponse})
async def on_structured(ctx: Context, sender: str, msg: TrendRequest):
    await ctx.send(sender, trend_scout(msg))

agent.include(structured, publish_manifest=True)
if __name__ == "__main__":
    agent.run()
