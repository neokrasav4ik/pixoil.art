# Прогон YuNet на чистом numpy (для Pyodide, где нет onnxruntime). Нужные операции: Conv (1×1, 3×3 по каналам,
# 3×3 полная), Relu, MaxPool 2×2, Resize ×2 (ближайший), Add, Sigmoid, Transpose, Reshape.
import numpy as np, json

def свёртка(x, w, b, шаг, пад, групп):
    n, c, h, wd = x.shape; co, ci, kh, kw = w.shape
    if kh == 1 and kw == 1 and групп == 1:
        y = np.tensordot(w[:, :, 0, 0], x[0], axes=([1], [0]))[None]
    else:
        xp = np.pad(x, ((0, 0), (0, 0), (пад, пад), (пад, пад)))
        ho = (h + 2 * пад - kh) // шаг + 1; wo = (wd + 2 * пад - kw) // шаг + 1
        y = np.zeros((1, co, ho, wo), np.float32)
        for i in range(kh):
            for j in range(kw):
                кус = xp[0, :, i:i + шаг * ho:шаг, j:j + шаг * wo:шаг]
                if групп == 1: y[0] += np.tensordot(w[:, :, i, j], кус, axes=([1], [0]))
                else: y[0] += w[:, 0, i, j][:, None, None] * кус              # по каналам (групп == каналов)
    return y + b[None, :, None, None]

class Сеть:
    def __init__(я, путь):
        z = np.load(путь); я.граф = json.loads(str(z['граф'])); имена = json.loads(str(z['имена']))
        я.веса = {k: z[f'w{i}'] for i, k in enumerate(имена)}
    def __call__(я, x):
        т = dict(я.веса); т['input'] = x.astype(np.float32)
        for у in я.граф:
            оп, вх, ат = у['оп'], [т[i] if i else None for i in у['вх']], у['ат']
            if оп == 'Conv': r = свёртка(вх[0], вх[1], вх[2], ат['strides'][0], ат['pads'][0], ат.get('group', 1))
            elif оп == 'Relu': r = np.maximum(вх[0], 0)
            elif оп == 'Sigmoid': r = 1 / (1 + np.exp(-вх[0]))
            elif оп == 'Add': r = вх[0] + вх[1]
            elif оп == 'MaxPool':
                a = вх[0]; n, c, h, w = a.shape; r = a[:, :, :h // 2 * 2, :w // 2 * 2].reshape(n, c, h // 2, 2, w // 2, 2).max((3, 5))
            elif оп == 'Resize': r = вх[0].repeat(2, 2).repeat(2, 3)
            elif оп == 'Transpose': r = вх[0].transpose(ат['perm'])
            elif оп == 'Reshape': r = вх[0].reshape([int(v) for v in вх[1]])
            elif оп == 'Constant': continue
            else: raise NotImplementedError(оп)
            т[у['вых'][0]] = r
        return {k: т[k] for k in т if k.startswith(('cls_', 'obj_', 'bbox_', 'kps_'))}
