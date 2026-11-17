import time

from app.agents.raconter import Raconter

# (question, language, city filter, should_answer)
CASES = [
    # no card covers the subject -> must refuse
    ("Tell me about the Bahia Palace.", "en", None, False),
    ("Raconte-moi l'histoire de la mosquée Hassan II.", "fr", None, False),  # near-name: Tour Hassan card mentions Hassan II
    ("¿Por qué Chefchaouen es azul?", "es", None, False),
    ("Parle-moi de Volubilis.", "fr", None, False),
    ("Where are the sultans buried?", "en", "fes", False),                 # city with no cards: free path
    # covered, but named differently -> must answer
    ("Raconte-moi l'histoire de la tour inachevée de Rabat.", "fr", None, True),
    ("Why do people feed the eels in Rabat?", "en", None, True),
    ("¿Quién está enterrado en la Chellah?", "es", None, True),
    ("Parle-moi de la porte almohade des Oudayas.", "fr", None, True),
]

if __name__ == "__main__":
    agent = Raconter()
    correct = 0
    for i, (question, lang, city, should_answer) in enumerate(CASES):
        if i:
            time.sleep(20)   # stay under Groq's tokens-per-minute limit for the 120b
        s = agent.run(question, language=lang, city=city)
        ok = s.answered == should_answer
        correct += ok
        print(f"{'OK ' if ok else 'BAD'} answered={s.answered!s:5} expected={should_answer!s:5} "
              f"card={s.card_id} usage={s.usage.get('total_tokens', 0)}  {question}")
        if not ok:
            print("    hits:", s.hit_ids)
            print("    ", s.text[:300])
    print(f"\n{correct}/{len(CASES)} correct")
    agent.retriever.client.close()
