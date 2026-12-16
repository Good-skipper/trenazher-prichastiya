# -*- coding: utf-8 -*-
"""HTML/CSS-поздравление на экране результата (только зачёт).

Чистая функция ``html(mark)`` возвращает строку для st.markdown(unsafe_allow_html=True):
«5» — крупная цифра и много шариков, «4» — меньше шариков, «3» — дождик,
«2» — плачущий смайлик. Уважается prefers-reduced-motion.
"""

_CSS = """
<style>
@keyframes ce-pop {
  from { transform: scale(.3) rotate(-8deg); opacity: 0; }
  60%  { transform: scale(1.12) rotate(2deg); opacity: 1; }
  to   { transform: scale(1) rotate(0); opacity: 1; }
}
@keyframes ce-rise {
  0%   { transform: translateY(0) rotate(-4deg); opacity: 0; }
  12%  { opacity: 1; }
  100% { transform: translateY(-330px) rotate(6deg); opacity: 0; }
}
@keyframes ce-fall {
  0%   { transform: translateY(-30px); opacity: 0; }
  15%  { opacity: 1; }
  100% { transform: translateY(250px); opacity: 0; }
}
@keyframes ce-wobble {
  0%, 100% { transform: translateY(0) rotate(-3deg); }
  50%      { transform: translateY(-6px) rotate(3deg); }
}
.ce-wrap { position: relative; height: 250px; overflow: hidden; margin: 6px 0 10px; }
.ce-center { position: absolute; inset: 0; display: flex; align-items: center;
  justify-content: center; }
.ce-row { gap: 3vw; }
.ce-digit { position: relative; z-index: 2; font-size: clamp(84px, 26vw, 138px); font-weight: 800; line-height: 1;
  font-family: "Segoe UI", "Trebuchet MS", sans-serif;
  animation: ce-pop .9s cubic-bezier(.2, 1.4, .4, 1); }
.ce-gold  { color: #f0932b; text-shadow: 0 4px 0 #c9720f, 0 10px 22px rgba(240, 147, 43, .45); }
.ce-green { color: #3f9c35; text-shadow: 0 4px 0 #2e7526, 0 10px 22px rgba(63, 156, 53, .4); }
.ce-blue  { color: #3a7bd5; text-shadow: 0 4px 0 #2a5aa0, 0 10px 22px rgba(58, 123, 213, .4); }
.ce-grey  { color: #6b7683; text-shadow: 0 4px 0 #4d5763, 0 10px 22px rgba(107, 118, 131, .35); }
.ce-item { position: absolute; z-index: 1; bottom: 2%; line-height: 1;
  animation-timing-function: linear; animation-fill-mode: both; }
.ce-item.ce-up { animation-name: ce-rise; animation-iteration-count: infinite; }
.ce-item.ce-down { top: 0; bottom: auto; animation-name: ce-fall;
  animation-timing-function: ease-in; animation-iteration-count: infinite; }
.ce-face { font-size: clamp(64px, 18vw, 96px); display: inline-block;
  position: relative; animation: ce-wobble 2.4s ease-in-out infinite; }
.ce-tear { position: absolute; font-size: 20px; animation: ce-fall 2.4s linear infinite; }
@media (prefers-reduced-motion: reduce) {
  .ce-digit, .ce-item, .ce-face, .ce-tear { animation: none !important; }
}
@media (max-width: 400px) {
  .ce-row { flex-direction: column; gap: 0; }
  .ce-wrap { height: 270px; }
}
</style>
"""

_LEFT = [4, 12, 20, 28, 36, 44, 52, 60, 68, 76, 84, 92,
         8, 16, 24, 32, 40, 48, 56, 64]


def _balloons(n: int, size: int = 34) -> str:
    parts = []
    for i in range(n):
        left = _LEFT[i % len(_LEFT)]
        delay = round(0.25 * (i % 5) + 0.1 * (i // 5), 2)
        dur = 3.4 + 0.5 * (i % 4)
        parts.append(
            f'<span class="ce-item ce-up" style="left:{left}%;font-size:{size}px;'
            f'animation-delay:{delay}s;animation-duration:{dur}s">🎈</span>'
        )
    return "".join(parts)


def _rain(n: int = 16) -> str:
    parts = []
    for i in range(n):
        left = _LEFT[i % len(_LEFT)]
        delay = round(0.22 * (i % 6), 2)
        dur = 1.5 + 0.35 * (i % 5)
        parts.append(
            f'<span class="ce-item ce-down" style="left:{left}%;font-size:22px;'
            f'animation-delay:{delay}s;animation-duration:{dur}s">💧</span>'
        )
    return "".join(parts)


def _scene(mark: str) -> str:
    if mark == "5":
        return '<span class="ce-digit ce-gold">5</span>' + _balloons(16)
    if mark == "4":
        return '<span class="ce-digit ce-green">4</span>' + _balloons(7)
    if mark == "3":
        return '<span class="ce-digit ce-blue">3</span>' + _rain()
    if mark == "2":
        tears = "".join(
            f'<span class="ce-tear" style="left:{x}%;top:52%;'
            f'animation-delay:{d}s">💧</span>'
            for x, d in ((14, 0.2), (70, 1.1), (22, 1.6), (62, 0.7))
        )
        return ('<span class="ce-digit ce-grey">2</span>'
                f'<span class="ce-face">😢{tears}</span>')
    return ""


def html(mark: str) -> str:
    """Собрать HTML-поздравление для отметки (5/4/3/2); иначе — пустая строка."""
    scene = _scene(mark)
    if not scene:
        return ""
    return (f'{_CSS}<div class="ce-wrap"><div class="ce-center ce-row">'
            f'{scene}</div></div>')
