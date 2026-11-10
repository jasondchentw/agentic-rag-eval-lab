"""P11：印出三種斷詞把同一句話切成什麼。用法：../.venv/bin/python show_tokens.py [句子]"""
import sys
import retrievers as R

samples = sys.argv[1:] or [R.CORPUS["refund"], "東西買了不滿意，多久內可以把錢拿回來",
                           R.CORPUS["password"], "我的登入連結過期了"]
for s in samples:
    print(s)
    for name, tok in R.TOKENIZERS.items():
        print(f"  {name:8} {' | '.join(tok(s)) or '（空的，什麼都沒切出來）'}")
    print()
