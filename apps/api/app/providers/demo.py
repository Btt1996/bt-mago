import asyncio, re
from typing import AsyncIterator
from .base import BaseProvider
from ..language import detect_language

# DEMO MODE: no model, no network. Heuristic, canned-but-useful replies.
REPLIES = {
 "derja": "أهلا بيك في **BT MAGO** — أنا في وضع التجربة (demo mode)، ما فمّاش موديل مربوط توّة. نفهم الدارجة التونسية، العربية، الفرنسية والإنجليزية. اسألني على تونس، على قرطاج وماغو، ولا جرّب تبدّل اللغة من القائمة الفوق.",
 "arabic": "أهلاً بك في **BT MAGO** — أنا في وضع التجربة (demo mode) ولا يوجد نموذج مربوط حالياً. أفهم الدارجة التونسية والعربية والفرنسية والإنجليزية. اسألني عن تونس أو قرطاج أو جرّب تغيير اللغة.",
 "french": "Bienvenue sur **BT MAGO** — je suis en mode démo, aucun modèle n'est connecté pour l'instant. Je comprends la derja tunisienne, l'arabe, le français et l'anglais. Posez-moi une question sur la Tunisie, Carthage ou Mago.",
 "english": "Welcome to **BT MAGO** — I'm in demo mode, so no live model is connected yet. I understand Tunisian Derja, Arabic, French and English. Ask me about Tunisia, Carthage, or Mago — or switch language above.",
}
FACTS = [
 (r"mago|ماغو|carthage|قرطاج", {
   "english": "**Mago** was a Carthaginian agricultural writer whose 28-volume treatise was translated into Latin on the Roman Senate's orders after Carthage fell — a rare honour. BT MAGO is named after him: *Intelligence born in Carthage.*",
   "french": "**Mago** était un agronome carthaginois dont le traité en 28 volumes fut traduit en latin sur ordre du Sénat romain après la chute de Carthage. BT MAGO porte son nom : *Intelligence born in Carthage.*",
   "arabic": "**ماغو** كان عالماً قرطاجياً في الفلاحة، وكتابه في 28 مجلداً تُرجم إلى اللاتينية بأمر من مجلس الشيوخ الروماني بعد سقوط قرطاج. سُمّي BT MAGO على اسمه.",
   "derja": "**ماغو** كان عالم قرطاجي في الفلاحة، كتابو في 28 مجلد ترجموه للاتينية بأمر من الرومان بعد ما طاحت قرطاج. BT MAGO تسمّى على اسمو."}),
 (r"tunis|تونس|beja|باجة|sfax|صفاقس|sousse|سوسة", {
   "english": "Tunisia 🇹🇳 — capital Tunis; other major cities include Sfax, Sousse and Béja in the north-west, known for agriculture. BT MAGO's corpus work covers Béja/north-west, Tunis, Sfax and Sousse varieties of Derja.",
   "french": "La Tunisie 🇹🇳 — capitale Tunis ; grandes villes : Sfax, Sousse et Béja au nord-ouest, région agricole. Le corpus MAGO couvre les variétés de Béja, Tunis, Sfax et Sousse.",
   "arabic": "تونس 🇹🇳 — العاصمة تونس، ومن مدنها صفاقس وسوسة وباجة في الشمال الغربي المشهورة بالفلاحة. يغطي مدوّنة MAGO لهجات باجة وتونس وصفاقس وسوسة.",
   "derja": "تونس 🇹🇳 — العاصمة تونس، وفمّا صفاقس وسوسة وباجة في الشمال الغربي المعروفة بالفلاحة. مدوّنة MAGO تغطي لهجات باجة وتونس وصفاقس وسوسة."}),
 (r"code|python|برمجة|كود", {
   "english": "Here's a small example:\n\n```python\ndef ahla(name):\n    return f'Ahla bik, {name}!'\n\nprint(ahla('Tunis'))\n```\n\nIn demo mode I can't run code — connect a model key for full coding help.",
   "french": "Voici un petit exemple :\n\n```python\ndef ahla(name):\n    return f'Ahla bik, {name}!'\n```\n\nEn mode démo je ne peux pas exécuter de code.",
   "arabic": "مثال صغير:\n\n```python\ndef ahla(name):\n    return f'Ahla bik, {name}!'\n```",
   "derja": "مثال صغير:\n\n```python\ndef ahla(name):\n    return f'Ahla bik, {name}!'\n```"}),
]

class DemoProvider(BaseProvider):
    name = "demo"
    async def chat(self, messages, language="auto"):
        user = next((m["content"] for m in reversed(messages) if m["role"]=="user"), "")
        lang = detect_language(user) if language in ("auto", None) else language
        low = user.lower()
        for pat, by_lang in FACTS:
            if re.search(pat, low): return "[DEMO MODE] " + by_lang.get(lang, by_lang["english"])
        return "[DEMO MODE] " + REPLIES.get(lang, REPLIES["english"]) + f"\n\nYou said: «{user[:120]}»"
    async def stream(self, messages, language="auto"):
        text = await self.chat(messages, language)
        for tok in re.findall(r"\S+\s*", text):
            yield tok
            await asyncio.sleep(0.01)
