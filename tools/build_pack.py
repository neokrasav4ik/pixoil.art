# Собирает site/pack.zip: всё, что Python сайта распаковывает в Pyodide (конвейер, раскладка, письмо, движок aibrush).
# Запуск из корня репозитория: python3 tools/build_pack.py
import os, zipfile
КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ВЫХОД = os.path.join(КОРЕНЬ, 'pack.zip')
# Из движка: код кисть/*.py и пресеты. Не везём кисть/*.json (25 МБ калибровок: письмо их не открывает, движок грузит их
# лениво только из нагрузка_для / план_покрытия / борозды_для) и рука/ + рука.json (рука включается у холста с журналом
# и делает лист случайным — сайту не нужна). Проверено экспертом по движку: лист бит в бит тот же.
состав = [('py', '', None), (os.path.join('aibrush', 'движок'), os.path.join('aibrush', 'движок'), ('кисть', 'пресеты'))]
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
                if not только and not (f.endswith('.py') or f.endswith('.npz') or (f.endswith('.json') and os.path.basename(root) == 'стили') or f == 'ручки.json'): continue      # стили умного художника (общее + отличия) и таблица ручек
                if только and rel.split(os.sep)[0] == 'кисть' and not f.endswith('.py'): continue
                z.write(os.path.join(root, f), os.path.normpath(os.path.join(dst, rel, f)))
                n += 1
print(ВЫХОД, n, 'файлов', round(os.path.getsize(ВЫХОД) / 1e6, 1), 'МБ')
