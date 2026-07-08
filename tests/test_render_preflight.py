"""render.py draft preflight: detect a hard-coded OpenAIService in a scene.

A scene that constructs OpenAIService directly bypasses the AGEATION_TTS=gtts
draft switch and hangs the free render on an interactive key prompt; the
AST preflight is what turns that into a fast, clear failure without tripping on
docstrings/comments that merely mention the class.
"""

import importlib.util
import os

RENDER = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "render.py")


def _load():
    spec = importlib.util.spec_from_file_location("render_mod", RENDER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _scene(tmp_path, src: str):
    path = tmp_path / "scene.py"
    path.write_text(src)
    return str(path)


def test_flags_direct_openai_construction(tmp_path):
    r = _load()
    src = 'def make_speech_service():\n    return OpenAIService(voice="nova")\n'
    assert r.constructs_openai_service(_scene(tmp_path, src))


def test_ignores_speech_service_call(tmp_path):
    r = _load()
    src = 'def make_speech_service():\n    return speech_service()\n'
    assert not r.constructs_openai_service(_scene(tmp_path, src))


def test_ignores_the_word_in_a_comment_import(tmp_path):
    # Importing the class for a type hint / re-export is not construction.
    r = _load()
    src = "from manim_voiceover.services.openai import OpenAIService  # noqa\n"
    assert not r.constructs_openai_service(_scene(tmp_path, src))


def test_ignores_the_word_in_a_docstring(tmp_path):
    r = _load()
    src = '"""Final voice may use OpenAIService."""\n'
    assert not r.constructs_openai_service(_scene(tmp_path, src))
