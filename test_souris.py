import random, souris
def test_trajets():
    for i in range(400):
        r = random.Random(i); a, b = (r.randint(0, 1900), r.randint(0, 1000)), (r.randint(0, 1900), r.randint(0, 1000)); t = souris.trajet(a, b, 40, r)
        assert t[-1][1:] == b and t[-1][0] <= .45 and all(x[0] <= y[0] for x, y in zip(t, t[1:]))
        assert all(-80 <= x <= 1980 and -80 <= y <= 1080 for _, x, y in t)
def test_vise_dans_l_element():
    for i in range(400):
        x, y = souris.dans(500, 300, 90, 24, random.Random(i)); assert abs(x - 500) <= 26 and abs(y - 300) <= 7
