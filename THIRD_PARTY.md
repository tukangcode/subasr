# Asal kode dan model

- [tukangcode/subgen, commit 115f72c](https://github.com/tukangcode/subgen/tree/115f72c917e3fd87c49bb8f11ce14c4043873be3).
  SubASR menggunakan kembali modul ekspor dan sebagian kode Cue serta
  pembungkusan teks. Impor disesuaikan dan segmentasi TinyASR ditambahkan.
- [TinyASR, commit 388ffb2](https://github.com/dkaraush/tinyasr/tree/388ffb2eb7d3ba39d9c6b39272f2d6a47b1dc454)
  oleh kontributor TinyASR, Apache-2.0. Setup mengubah tipe library Cargo
  menjadi cdylib untuk C API v10. Lisensi upstream terdapat di folder source
  runtime. [Model card](https://huggingface.co/TelegramMessenger/TinyASR).
- [Silero VAD](https://github.com/snakers4/silero-vad) oleh Silero Team, MIT.
- [FFmpeg](https://ffmpeg.org/) dipanggil sebagai program eksternal.

## Silero VAD license

MIT License

Copyright (c) 2020-present Silero Team

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
