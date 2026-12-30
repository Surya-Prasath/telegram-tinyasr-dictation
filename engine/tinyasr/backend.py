"""TinyASR API v10 adapter. The desktop application only uses this interface."""
import ctypes as C
import gzip
import json
import os
from pathlib import Path
import shutil
import tempfile


class Engine:
    def __init__(self, library, model_path, vad_path, language, threads, beam):
        self.lib = C.CDLL(str(library))
        ptr, string, size = C.c_void_p, C.c_char_p, C.c_size_t
        for name, restype, args in [
            ('tinyasr_version', C.c_uint32, []),
            ('tinyasr_load_file', ptr, [string, string, string, size]),
            ('tinyasr_set_threads', None, [ptr, C.c_uint32]),
            ('tinyasr_session_new', ptr, [ptr, string, ptr, C.c_uint32, C.c_int, string, size]),
            ('tinyasr_session_push', string, [ptr, C.POINTER(C.c_float), size]),
            ('tinyasr_session_finish', string, [ptr]),
            ('tinyasr_session_free', None, [ptr]),
            ('tinyasr_free', None, [ptr]),
            ('tinyasr_lang_count', C.c_uint32, [ptr]),
            ('tinyasr_lang', string, [ptr, C.c_uint32]),
            ('tinylid_load', ptr, [C.POINTER(C.c_uint8), size]),
            ('tinylid_free', None, [ptr]),
            ('tinylid_set_vad', C.c_int32, [ptr, C.POINTER(C.c_uint8), size]),
            ('tinylid_set_threads', None, [ptr, C.c_uint32]),
            ('tinylid_detect', C.c_int32, [ptr, C.POINTER(C.c_float), size, string, string, size, C.POINTER(C.c_float)]),
        ]:
            fn = getattr(self.lib, name)
            fn.restype, fn.argtypes = restype, args
        if self.lib.tinyasr_version() != 10:
            raise RuntimeError('Unsupported TinyASR API version; this adapter requires version 10')
        self.language, self.beam = language.encode(), beam
        self.model = None
        with tempfile.TemporaryDirectory(prefix='tinyasr-model-') as temp:
            paths = []
            for i, path in enumerate((Path(model_path), Path(vad_path))):
                if path.suffix == '.gz':
                    output = Path(temp) / str(i)
                    with gzip.open(path, 'rb') as src, output.open('wb') as dst:
                        shutil.copyfileobj(src, dst)
                    paths.append(output)
                else:
                    paths.append(path)
            err = C.create_string_buffer(512)
            self.model = self.lib.tinyasr_load_file(*(os.fsencode(p) for p in paths), err, len(err))
            if not self.model:
                raise RuntimeError(err.value.decode())
        self.lib.tinyasr_set_threads(self.model, threads)
        self.lid = None

    def enable_detection(self, path, vad_path, candidates, threads):
        supported = {self.lib.tinyasr_lang(self.model, i).decode().lower()
                     for i in range(self.lib.tinyasr_lang_count(self.model))}
        if any(code.lower() not in supported for code in candidates):
            raise ValueError(f'Detection candidates must be exact language codes in the selected model: {sorted(supported)}')
        def read(path):
            path = Path(path)
            return gzip.open(path, 'rb').read() if path.suffix == '.gz' else path.read_bytes()
        data = read(path)
        buf = (C.c_uint8 * len(data)).from_buffer_copy(data)
        self.lid = self.lib.tinylid_load(buf, len(data))
        if not self.lid:
            raise ValueError('Could not load language identification model')
        vad = read(vad_path)
        buf = (C.c_uint8 * len(vad)).from_buffer_copy(vad)
        if self.lib.tinylid_set_vad(self.lid, buf, len(vad)) != 0:
            raise ValueError('Could not configure language identification voice detection')
        self.lib.tinylid_set_threads(self.lid, threads)
        self.candidates = ','.join(candidates).encode()

    def detect(self, data):
        samples = (C.c_float * (len(data) // 4)).from_buffer_copy(data)
        lang, probability = C.create_string_buffer(32), C.c_float()
        result = self.lib.tinylid_detect(self.lid, samples, len(samples), self.candidates,
                                         lang, len(lang), C.byref(probability))
        if result < 0:
            raise RuntimeError('Language detection failed')
        return (lang.value.decode(), probability.value) if result else None

    def new_session(self, language=None):
        err = C.create_string_buffer(512)
        session = self.lib.tinyasr_session_new(self.model, language.encode() if language else self.language, None, self.beam, 0, err, len(err))
        if not session:
            raise RuntimeError(err.value.decode())
        return session

    def push(self, session, data):
        data = data[:len(data) // 4 * 4]
        samples = (C.c_float * (len(data) // 4)).from_buffer_copy(data)
        return json.loads(self.lib.tinyasr_session_push(session, samples, len(samples)) or b'[]')

    def finish(self, session):
        return json.loads(self.lib.tinyasr_session_finish(session) or b'[]')

    def free_session(self, session):
        self.lib.tinyasr_session_free(session)

    def close(self):
        if self.lid:
            self.lib.tinylid_free(self.lid)
            self.lid = None
        if self.model:
            self.lib.tinyasr_free(self.model)
            self.model = None
