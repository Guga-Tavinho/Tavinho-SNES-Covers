# Conversor de capa para sprites SNES: W x H (multiplos de 16), blocos 16x16, 8 paletas x 15 cores (BGR555).
# Saida: tiles 4bpp no layout da tabela OBJ (16 tiles por linha), paletas (256 B) e mapa de paleta por bloco.
import numpy as np
from PIL import Image

def to555(rgb):
    return np.clip(np.round(rgb / 255.0 * 31), 0, 31).astype(np.int32)

def from555(c):
    return (c * 255.0 / 31.0)

def kmeans(data, k, iters=12, seed=1):
    data = np.asarray(data, dtype=np.float64)
    if len(data) == 0: return np.zeros((k, data.shape[1]))
    rng = np.random.default_rng(seed)
    uniq = np.unique(data, axis=0)
    if len(uniq) <= k:
        c = np.zeros((k, data.shape[1])); c[:len(uniq)] = uniq
        if len(uniq): c[len(uniq):] = uniq[0]
        return c
    # k-means++
    c = [data[rng.integers(len(data))]]
    for _ in range(1, k):
        d = np.min(((data[:, None, :] - np.array(c)[None]) ** 2).sum(-1), axis=1)
        p = d / d.sum() if d.sum() > 0 else None
        c.append(data[rng.choice(len(data), p=p)])
    c = np.array(c)
    for _ in range(iters):
        lab = np.argmin(((data[:, None, :] - c[None]) ** 2).sum(-1), axis=1)
        for j in range(k):
            sel = data[lab == j]
            if len(sel): c[j] = sel.mean(0)
    return c

def quant_err(block, pal):
    d = ((block[:, None, :] - pal[None]) ** 2).sum(-1)
    return d.min(1).sum(), d.argmin(1)

FORCA_NITIDEZ = 70        # % da mascara de nitidez (igual a ferramenta do NES; 10-200 por capa)
ENQUADRAMENTOS = ('recortar', 'esticar', 'caber', 'manual')

def abrir_rgb(img):
    if isinstance(img, str): img = Image.open(img)
    img = img.convert('RGBA')
    preto = Image.new('RGBA', img.size, (0, 0, 0, 255))
    return Image.alpha_composite(preto, img).convert('RGB')      # transparencia sobre preto

def caixa_recorte(w, h, W, H):
    """Recorte central com a proporcao W:H (o mesmo da ferramenta do NES)."""
    s = max(W / w, H / h); cw, ch = W / s, H / s
    ox, oy = (w - cw) / 2, (h - ch) / 2
    return (ox, oy, ox + cw, oy + ch)

def reduzir(img, W, H, nitidez=0, enquadramento='recortar'):
    """Imagem W x H. nitidez: 0 = sem (media de area); N = Lanczos + mascara de nitidez de N%."""
    from PIL import ImageFilter
    im = abrir_rgb(img)
    filtro = Image.LANCZOS if nitidez else Image.BOX
    if enquadramento.startswith('manual:'):
        # quadro escolhido a mao: fracoes da imagem (x0, y0, x1, y1); fora da imagem = preto
        fx0, fy0, fx1, fy1 = [float(v) for v in enquadramento[7:].split(',')]
        box = (fx0 * im.width, fy0 * im.height, fx1 * im.width, fy1 * im.height)
        ix0, iy0, ix1, iy1 = int(np.floor(box[0])), int(np.floor(box[1])), int(np.ceil(box[2])), int(np.ceil(box[3]))
        rec = im.crop((ix0, iy0, ix1, iy1))                      # PIL preenche com preto o que sai da imagem
        out = rec.resize((W, H), filtro, box=(box[0] - ix0, box[1] - iy0, box[2] - ix0, box[3] - iy0))
    elif enquadramento == 'esticar':
        out = im.resize((W, H), filtro)
    elif enquadramento == 'caber':
        s = min(W / im.width, H / im.height)
        nw, nh = max(1, round(im.width * s)), max(1, round(im.height * s))
        out = Image.new('RGB', (W, H), (0, 0, 0))
        out.paste(im.resize((nw, nh), filtro), ((W - nw) // 2, (H - nh) // 2))
    else:
        out = im.resize((W, H), filtro, box=caixa_recorte(im.width, im.height, W, H))
    if nitidez:
        out = out.filter(ImageFilter.UnsharpMask(radius=1.0, percent=int(nitidez), threshold=1))
    return out

def convert(img, W=96, H=128, npal=8, ncol=15, iters=4, dither=0.0, nitidez=0, enquadramento='esticar'):
    img = reduzir(img, W, H, nitidez, enquadramento)
    px = np.asarray(img).astype(np.float64)
    bw, bh = W // 16, H // 16
    blocks = [px[by * 16:(by + 1) * 16, bx * 16:(bx + 1) * 16].reshape(-1, 3) for by in range(bh) for bx in range(bw)]
    # agrupamento inicial pela cor media + desvio
    feat = np.array([np.concatenate([b.mean(0), b.std(0)]) for b in blocks])
    cent = kmeans(feat, npal, seed=3)
    assign = np.argmin(((feat[:, None, :] - cent[None]) ** 2).sum(-1), axis=1)
    pals = None
    for it in range(iters):
        pals = []
        for j in range(npal):
            members = [blocks[i] for i in range(len(blocks)) if assign[i] == j]
            data = np.concatenate(members) if members else np.concatenate(blocks)
            p = kmeans(data, ncol, seed=7 + j)
            pals.append(from555(to555(p)))
        pals = np.array(pals)
        new = np.array([np.argmin([quant_err(b, pals[j])[0] for j in range(npal)]) for b in blocks])
        if (new == assign).all() and it > 0: break
        assign = new
    # indexacao (com difusao de erro opcional dentro de cada bloco)
    idx = np.zeros((H, W), dtype=np.int32)
    if not dither:  # sem difusao: cada pixel na cor mais proxima da paleta do bloco (vetorizado, mesmo resultado)
        for bi, b in enumerate(blocks):
            by, bx = divmod(bi, bw)
            d = ((b[:, None, :] - pals[assign[bi]][None]) ** 2).sum(-1)
            idx[by * 16:(by + 1) * 16, bx * 16:(bx + 1) * 16] = (d.argmin(1) + 1).reshape(16, 16)
        return dict(W=W, H=H, idx=idx, pals=pals, assign=assign)
    for bi, b in enumerate(blocks):
        by, bx = divmod(bi, bw)
        pal = pals[assign[bi]]
        blk = px[by * 16:(by + 1) * 16, bx * 16:(bx + 1) * 16].copy()
        for y in range(16):
            for x in range(16):
                c = blk[y, x]
                d = ((pal - c) ** 2).sum(1); k = int(d.argmin())
                idx[by * 16 + y, bx * 16 + x] = k + 1
                if dither:
                    e = (c - pal[k]) * dither
                    if x + 1 < 16: blk[y, x + 1] += e * 7 / 16
                    if y + 1 < 16:
                        if x > 0: blk[y + 1, x - 1] += e * 3 / 16
                        blk[y + 1, x] += e * 5 / 16
                        if x + 1 < 16: blk[y + 1, x + 1] += e * 1 / 16
    return dict(W=W, H=H, idx=idx, pals=pals, assign=assign)

def encode_tiles(conv):
    """Tiles 4bpp no layout da tabela OBJ: 16 tiles por linha de 8 px (largura maxima 128 px)."""
    W, H, idx = conv['W'], conv['H'], conv['idx']
    tw, th = W // 8, H // 8
    assert tw <= 16
    out = bytearray(th * 16 * 32)
    for ty in range(th):
        for tx in range(tw):
            t = ty * 16 + tx
            base = t * 32
            for y in range(8):
                row = idx[ty * 8 + y, tx * 8:(tx + 1) * 8]
                for plane in range(4):
                    v = 0
                    for x in range(8):
                        v |= ((int(row[x]) >> plane) & 1) << (7 - x)
                    off = base + y * 2 + (plane & 1) + (plane >> 1) * 16
                    out[off] = v
    return bytes(out)

def encode_pals(conv):
    out = bytearray(256)
    for j, pal in enumerate(conv['pals']):
        for k, c in enumerate(pal):
            r, g, b = to555(c)
            v = int(r) | (int(g) << 5) | (int(b) << 10)
            o = (j * 16 + k + 1) * 2
            out[o] = v & 0xFF; out[o + 1] = v >> 8
    return bytes(out)

def build_oam(conv, x0, y0, prio=3, table=0):
    """OAM completa (544 B): sprites 16x16 da capa + restantes fora da tela."""
    W, H = conv['W'], conv['H']
    bw, bh = W // 16, H // 16
    oam = bytearray(544)
    n = 0
    for by in range(bh):
        for bx in range(bw):
            pal = int(conv['assign'][by * bw + bx])
            tile = (by * 2) * 16 + bx * 2
            oam[n * 4:n * 4 + 4] = bytes([(x0 + bx * 16) & 0xFF, (y0 + by * 16 - 1) & 0xFF, tile & 0xFF,
                                          (tile >> 8 & 1) | (table & 1) | (pal << 1) | (prio << 4)])
            n += 1
    for i in range(n, 128):
        oam[i * 4:i * 4 + 4] = bytes([0, 224, 0, 0])   # Y=224: invisivel sem dar a volta na tela
    # tabela alta: tamanho pequeno (16x16), x bit9 = 0
    return bytes(oam), n

def preview(conv, scale=1):
    W, H, idx = conv['W'], conv['H'], conv['idx']
    img = np.zeros((H, W, 3), dtype=np.uint8)
    bw = W // 16
    for y in range(H):
        for x in range(W):
            pal = conv['pals'][conv['assign'][(y // 16) * bw + x // 16]]
            img[y, x] = np.clip(pal[idx[y, x] - 1], 0, 255)
    im = Image.fromarray(img)
    return im.resize((W * scale, H * scale), Image.NEAREST) if scale != 1 else im
