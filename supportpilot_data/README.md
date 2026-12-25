# SupportPilot data

## Start

```
pip install pandas pyarrow requests scikit-learn
python download_data.py
python baseline.py
```

`python download_data.py --wix` also downloads WixQA (about 55 MB more). You need it only for the optional benchmark.

## ShopKart files (made for this project)

ShopKart is an invented company. All names, orders and rules are invented.

| File | Rows | Used for |
| --- | --- | --- |
| `shopkart/articles.json` | 34 | Company rules. 32 are public. 2 are internal, and the AI must never show them to a customer |
| `shopkart/sample_tickets.csv` | 12 | Demo complaints |
| `shopkart/golden_questions.csv` | 80 | Search and reply tests. 60 have an answer in the rules, 20 do not |
| `shopkart/security_tests.csv` | 40 | 20 attacks and 20 harmless messages that look similar |

These files were written with AI help, so check them before you use the scores:

1. Read every rule and every `expected_fact`.
2. Add at least 20 questions of your own, or ask friends to write some without showing them the rules.

## Public datasets

| Dataset | Licence on its page | Used for |
| --- | --- | --- |
| [Bitext customer support](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) | CDLA-Sharing-1.0 | Category practice and the simple baseline. Synthetic |
| [deepset prompt-injections](https://huggingface.co/datasets/deepset/prompt-injections) | Apache-2.0 | Extra attack examples. Many are in German, so pick by hand |
| [WixQA](https://huggingface.co/datasets/Wix/WixQA) | MIT | Optional search benchmark with real customer questions |
| [WixQA Extended](https://huggingface.co/datasets/jniechcial/WixQA_Extended) | MIT | Optional questions that the AI should refuse |

`download_data.py` changes Bitext in three ways: it merges 11 categories into 7, fills in blanks such as `{{Order Number}}`, and removes repeated messages.

Add `public/` to `.gitignore`. Share the script, not the downloaded files.

## Scores to beat

Measured with `baseline.py`, with no AI model:

| Test | Score |
| --- | --- |
| Keyword search, correct article in the top 5 (60 ShopKart questions) | 67% |
| Category accuracy on Bitext (350 rows) | 99% |
| Category accuracy on ShopKart questions (60 rows) | 47% |

Bitext is too easy to prove that the AI is good. Use the ShopKart questions as the real test. With only 60 questions, a score can move by about 10 points by chance.
