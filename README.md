# 📝 X Video Transcript

X (Twitter) gönderilerindeki videoların **sesini metne döken**, yerel olarak çalışan
bir araç. Modern, koyu temalı web arayüzünde transkript **canlı olarak** akar; tek
tıkla `.txt`, `.srt` veya `.vtt` indirebilirsiniz. Bir komut satırı arayüzü de vardır.

İndirme için [`yt-dlp`](https://github.com/yt-dlp/yt-dlp), konuşma tanıma için
[`faster-whisper`](https://github.com/SYSTRAN/faster-whisper) kullanılır. Her şey
sizin makinenizde çalışır — ses dışarı gönderilmez, API anahtarı gerekmez.

<p align="center">
  <img src="assets/demo.gif" alt="X Video Transcript — canlı transkript demosu" width="820">
</p>

![Linux](https://img.shields.io/badge/Linux-✓-success) ![Python](https://img.shields.io/badge/Python-3.10+-blue) ![GPU](https://img.shields.io/badge/NVIDIA_GPU-otomatik-76b900)

## Özellikler

- 🔗 X video bağlantısını yapıştır → transkripti al
- ⚡ **GPU hızlandırma** (NVIDIA/CUDA) otomatik algılanır, yoksa CPU'ya düşer
- 🌊 Transkript model ürettikçe **gerçek zamanlı** ekrana akar (Server-Sent Events)
- 🎚️ Model boyutu (`tiny`→`large-v3`), dil ve "İngilizceye çevir" seçenekleri
- 🌍 99 dilde otomatik dil algılama
- 📋 Panoya kopyala · ⬇️ `.txt` / `.srt` / `.vtt` indir
- 🖥️ Web arayüzü **ve** komut satırı (CLI)

## Gereksinimler

- Linux · Python 3.10+
- `ffmpeg` (ses çıkarımı için) — `sudo apt install ffmpeg`
- *İsteğe bağlı:* CUDA destekli NVIDIA GPU (büyük hız artışı sağlar)

## Kurulum & Çalıştırma

```bash
./run.sh
```

İlk çalıştırmada `run.sh` sanal ortamı kurar, bağımlılıkları yükler, sunucuyu başlatır
ve tarayıcıyı `http://127.0.0.1:5000` adresinde açar. Sonraki çalıştırmalar anında olur.

Manuel kurulum isterseniz:

```bash
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
./venv/bin/python app.py        # http://127.0.0.1:5000
```

## Komut satırı kullanımı

```bash
# Ekrana düz metin
./venv/bin/python cli.py "https://x.com/kullanici/status/123"

# Büyük modelle, Türkçe, SRT altyazı dosyasına
./venv/bin/python cli.py URL --model large-v3 --lang tr --format srt -o altyazi.srt

# Yabancı dildeki videoyu İngilizceye çevirerek yaz
./venv/bin/python cli.py URL --task translate
```

| Seçenek | Açıklama | Varsayılan |
|---|---|---|
| `--model` | `tiny`, `base`, `small`, `medium`, `large-v3` | `base` |
| `--lang` | Dil kodu (`tr`, `en`…); boşsa otomatik | otomatik |
| `--task` | `transcribe` veya `translate` (→İngilizce) | `transcribe` |
| `--format` | `txt`, `srt`, `vtt` | `txt` |
| `-o` | Çıktı dosyası; verilmezse ekrana yazar | — |

## Model seçimi

| Model | Boyut | Hız | Doğruluk |
|---|---|---|---|
| `tiny` | ~75 MB | ⚡⚡⚡⚡ | ★★ |
| `base` | ~145 MB | ⚡⚡⚡ | ★★★ |
| `small` | ~480 MB | ⚡⚡ | ★★★★ |
| `medium` | ~1.5 GB | ⚡ | ★★★★ |
| `large-v3` | ~3 GB | 🐢 | ★★★★★ |

Model ilk kullanımda bir kez indirilir ve `~/.cache/huggingface` altında saklanır.

## Notlar

- **Gizli/korumalı gönderiler** giriş gerektirir. Bu durumda `transcriber.py` içindeki
  `dl_opts`'a yt-dlp'nin `"cookiesfrombrowser": ("firefox",)` (veya `chrome`) seçeneğini
  ekleyebilirsiniz.
- GPU başlatılamazsa araç otomatik olarak CPU'ya geçer (daha yavaş ama çalışır).
- İndirilen geçici ses dosyaları transkripsiyon sonrası otomatik silinir.

## Mimari

```
app.py            Flask sunucusu + SSE canlı akış uç noktaları
transcriber.py    yt-dlp indirme + faster-whisper transkripsiyon (çekirdek)
cli.py            Komut satırı arayüzü
templates/        index.html (arayüz)
static/css|js     Tasarım ve istemci mantığı
```
