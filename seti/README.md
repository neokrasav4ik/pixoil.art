# Сети «умного художника» / Networks of the smart painter

Файлы нужны только при включённой галочке «Умный художник (эксперимент)»: без неё сайт их не запрашивает.
The files are fetched only when the "Smart painter (experiment)" checkbox is on.

| Файл | Что даёт | Сеть | Лицензия весов | Откуда |
|---|---|---|---|---|
| `da2s_h.onnx` (49,6 МБ) | глубина: план, край предмета, наклон | Depth Anything V2 Small, вход 518×518 | Apache-2.0 (только Small) | DepthAnything/Depth-Anything-V2; ONNX из fabio-sim/Depth-Anything-ONNX v2.0.0 |
| `selfie_h.onnx` (8,3 МБ) | человек: волосы, кожа, лицо, одежда, вещи | MediaPipe selfie multiclass 256 | Apache-2.0 (карточка модели Google) | переведена из TFLite в ONNX |
| `ade_mnv2.onnx` (9,2 МБ) | сцена: небо, вода, зелень, земля, постройки | DeepLabV3-MobileNetV2, ADE20K, вход 513 | Apache-2.0 (tensorflow/models); набор ADE20K — снимки «для некоммерческих исследований и обучения», разметка BSD-3 | переведена из графа TensorFlow в ONNX |
| `u2netp_h.onnx` (2,3 МБ) | заметный предмет | U2-Net-p, вход 320×320 | Apache-2.0 | xuebinqin/U-2-Net, выпуск rembg |

`_h` в имени: большие веса хранятся как float16 и разворачиваются в float32 при загрузке, счёт идёт в float32.
Исполнитель: `ort/` — onnxruntime-web 1.31.1 (MIT), WebAssembly, один поток.
Лица ищет YuNet (MIT, opencv_zoo), он уже есть на сайте (`py/раскладка/сети/yunet.npz`).

Набор сетей утверждён 5 декабря 2026 года. Полная таблица с размером, временем и памятью в браузере — в сдаче смены 20 проекта.
Контрольные суммы (md5): `da2s_h` 192002b7f0df626f295cacfd9a634af7, `selfie_h` f56897c1e1a55e431515c3482afcedc7,
`ade_mnv2` d8893fa85615614e2c2be5f0526c86f8, `u2netp_h` 922a8b695921f287e48e5b3cdad9c266.
