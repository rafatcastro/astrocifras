from astrocifras.etapas.baixar import id_do_video


def test_id_do_video_nas_formas_comuns():
    i = "dQw4w9WgXcQ"
    assert id_do_video(f"https://www.youtube.com/watch?v={i}") == i
    assert id_do_video(f"https://www.youtube.com/watch?v={i}&t=42s") == i
    assert id_do_video(f"https://youtube.com/watch?list=PL1&v={i}") == i
    assert id_do_video(f"https://youtu.be/{i}?si=abc") == i
    assert id_do_video(f"https://www.youtube.com/shorts/{i}") == i
    assert id_do_video(f"https://music.youtube.com/watch?v={i}") == i
    assert id_do_video(f"  https://m.youtube.com/watch?v={i}  ") == i


def test_id_do_video_invalido():
    assert id_do_video("https://vimeo.com/123") is None
    assert id_do_video("não é link") is None
    assert id_do_video("") is None
