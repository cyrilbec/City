import io
BASE = 'E:/Cities/CityGame/unreal/VieuxCarre/Plugins/'
def edit(p, pairs):
    f = BASE + p
    s = io.open(f, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in s else '\n'
    s = s.replace('\r\n', '\n')
    for pair in pairs:
        a, b = pair[0], pair[1]
        n = pair[2] if len(pair) > 2 else 1
        assert s.count(a) == n, (p, a, s.count(a))
        s = s.replace(a, b)
    io.open(f, 'w', encoding='utf-8', newline='').write(s.replace('\n', nl))
