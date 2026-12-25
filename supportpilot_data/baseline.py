"""Scores of two simple models with no AI. Your project must beat the ShopKart ones.

Setup:   pip install pandas scikit-learn
Run:     python download_data.py   (once, before this)
         python baseline.py
"""
import json
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score

HERE = Path(__file__).parent

articles = json.loads((HERE / "shopkart/articles.json").read_text(encoding="utf-8"))
articles = [a for a in articles if a["visibility"] == "public"]
questions = pd.read_csv(HERE / "shopkart/golden_questions.csv", keep_default_na=False)
questions = questions[questions["answerable"] == "yes"]

# 1. Search: is the correct article in the top 5 keyword matches?
search = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True)
article_vectors = search.fit_transform([a["title"] + " " + a["body"] for a in articles])
scores = (search.transform(questions["question"]) @ article_vectors.T).toarray()

hits = 0
for row, correct in zip(scores, questions["article_id"]):
    best = [i for i in row.argsort()[::-1][:5] if row[i] > 0]
    hits += correct in [articles[i]["id"] for i in best]
print(f"Keyword search, hit@5: {hits}/{len(questions)} = {hits / len(questions):.0%}")

# 2. Category: learn from Bitext, then test on Bitext and on ShopKart questions.
train = pd.read_csv(HERE / "public/bitext_train.csv")
test = pd.read_csv(HERE / "public/bitext_test.csv")
words = TfidfVectorizer(ngram_range=(1, 2))
model = LogisticRegression(max_iter=2000, C=10)
model.fit(words.fit_transform(train["message"]), train["category"])

for name, text, correct in [
    ("Bitext test", test["message"], test["category"]),
    ("ShopKart questions", questions["question"], questions["category"]),
]:
    guess = model.predict(words.transform(text))
    accuracy = accuracy_score(correct, guess)
    f1 = f1_score(correct, guess, average="macro")
    print(f"Category, {name}: accuracy {accuracy:.0%}, macro F1 {f1:.2f} ({len(text)} rows)")
