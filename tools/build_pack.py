# Собирает site/pack.zip: всё, что Python сайта распаковывает в Pyodide (конвейер, раскладка, письмо, движок aibrush).
# Запуск из корня репозитория: python3 tools/build_pack.py
import os, zipfile
КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ВЫХОД = os.path.join(КОРЕНЬ, 'pack.zip')
состав = [('py', '', None), (os.path.join('aibrush', 'движок'), os.path.join('aibrush', 'движок'), ('кисть', 'пресеты', 'рука', 'рука.json'))]
n = 0
with zipfile.ZipFile(ВЫХОД, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for src, dst, только in состав:
        base = os.path.join(КОРЕНЬ, src)
        for root, dirs, files in os.walk(base):
            dirs[:] = sorted(d for d in dirs if d != '__pycache__' and d != 'проверка')
            rel = os.path.relpath(root, base)
            if только and rel != '.' and rel.split(os.sep)[0] not in только: continue
            for f in sorted(files):
                if f.endswith('.pyc'): continue
                if только and rel == '.' and f not in только: continue
                if not только and not (f.endswith('.py') or f.endswith('.npz')): continue
                z.write(os.path.join(root, f), os.path.normpath(os.path.join(dst, rel, f)))
                n += 1
print(ВЫХОД, n, 'файлов', round(os.path.getsize(ВЫХОД) / 1e6, 1), 'МБ')
