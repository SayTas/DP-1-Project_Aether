// liquid-glass.js
(() => {
const refractionSupported = CSS.supports('backdrop-filter', 'url("#glass")');

const NS = 'http://www.w3.org/2000/svg';
let defs = null;
let uid = 0;

function svgDefs() {
    if (defs) return defs;
    const svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('width', '0');
    svg.setAttribute('height', '0');
    svg.style.position = 'absolute';
    defs = document.createElementNS(NS, 'defs');
    svg.appendChild(defs);
    document.body.appendChild(svg);
    return defs;
}

function lensMap(w, h, radius, bezel) {
    const canvas = document.createElement('canvas');
    canvas.width = w;
    canvas.height = h;
    const ctx = canvas.getContext('2d');
    const img = ctx.createImageData(w, h);
    const px = img.data;
    const hx = w / 2, hy = h / 2;
    const r = Math.min(radius, hx, hy);
    const sdf = (x, y) => {
        const qx = Math.abs(x - hx) - (hx - r);
        const qy = Math.abs(y - hy) - (hy - r);
        return Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) + Math.min(Math.max(qx, qy), 0) - r;
    };
    for (let y = 0; y < h; y++) {
        for (let x = 0; x < w; x++) {
            const cx = x + 0.5, cy = y + 0.5;
            const depth = -sdf(cx, cy);
            let red = 128, green = 128;
            if (depth > 0 && depth < bezel) {
                const gx = sdf(cx + 1, cy) - sdf(cx - 1, cy);
                const gy = sdf(cx, cy + 1) - sdf(cx, cy - 1);
                const len = Math.hypot(gx, gy) || 1;
                const t = 1 - depth / bezel;
                const m = 1 - Math.sqrt(1 - t * t);
                red = 128 - (gx / len) * m * 127;
                green = 128 - (gy / len) * m * 127;
            }
            const i = (y * w + x) * 4;
            px[i] = red;
            px[i + 1] = green;
            px[i + 2] = 128;
            px[i + 3] = 255;
        }
    }
    ctx.putImageData(img, 0, 0);
    return canvas.toDataURL();
}

function el(name, attrs) {
    const node = document.createElementNS(NS, name);
    for (const k in attrs) node.setAttribute(k, attrs[k]);
    return node;
}

function buildFilter(filter, w, h, map, strength, dispersion) {
    filter.replaceChildren();
    for (const [k, v] of Object.entries({ x: 0, y: 0, width: w, height: h })) filter.setAttribute(k, v);
    filter.appendChild(el('feImage', { href: map, x: 0, y: 0, width: w, height: h, preserveAspectRatio: 'none', result: 'raw' }));
    filter.appendChild(el('feGaussianBlur', { in: 'raw', stdDeviation: 1.2, edgeMode: 'duplicate', result: 'map' }));
    const shift = (scale, result) => el('feDisplacementMap', { in: 'SourceGraphic', in2: 'map', scale, xChannelSelector: 'R', yChannelSelector: 'G', result });
    if (!dispersion) {
        filter.appendChild(shift(strength, 'out'));
        return;
    }
    const channels = [['r', '1 0 0 0 0'], ['g', '0 1 0 0 0'], ['b', '0 0 1 0 0']];
    channels.forEach(([c, row], i) => {
        filter.appendChild(shift(strength * (1 + dispersion * i), `d${c}`));
        const rows = channels.map(([k]) => (k === c ? row : '0 0 0 0 0')).join(' ');
        filter.appendChild(el('feColorMatrix', { in: `d${c}`, type: 'matrix', values: `${rows} 0 0 0 1 0`, result: c }));
    });
    filter.appendChild(el('feComposite', { in: 'r', in2: 'g', operator: 'arithmetic', k2: 1, k3: 1, result: 'rg' }));
    filter.appendChild(el('feComposite', { in: 'rg', in2: 'b', operator: 'arithmetic', k2: 1, k3: 1 }));
}

function refract(target, options = {}) {
    if (!refractionSupported) return { update() { }, destroy() { } };
    const id = `liquid-glass-${++uid}`;
    const filter = el('filter', { id, filterUnits: 'userSpaceOnUse', primitiveUnits: 'userSpaceOnUse', 'color-interpolation-filters': 'sRGB' });
    svgDefs().appendChild(filter);
    let opts = { strength: 60, bezel: 22, dispersion: 0, ...options };
    let key = '', mapKey = '', map = '';

    const draw = () => {
        const w = Math.round(target.offsetWidth), h = Math.round(target.offsetHeight);
        if (!w || !h) return;
        const radius = parseFloat(getComputedStyle(target).borderTopLeftRadius) || 0;
        const next = `${w}x${h}r${radius}b${opts.bezel}s${opts.strength}d${opts.dispersion}`;
        if (next === key) return;
        key = next;
        if (!opts.strength) {
            target.classList.remove('is-refracting');
            return;
        }
        const nextMap = `${w}x${h}r${radius}b${opts.bezel}`;
        if (nextMap !== mapKey) { mapKey = nextMap; map = lensMap(w, h, radius, opts.bezel); }
        buildFilter(filter, w, h, map, opts.strength, opts.dispersion);
        target.style.setProperty('--lg-refract', `url(#${id})`);
        target.classList.add('is-refracting');
    };

    const ro = new ResizeObserver(draw);
    ro.observe(target);
    draw();
    return {
        update(next) { opts = { ...opts, ...next }; draw(); },
        destroy() { ro.disconnect(); filter.remove(); target.classList.remove('is-refracting'); target.style.removeProperty('--lg-refract'); }
    };
}

const lenses = new WeakMap();
const targets = '[data-refract], #choose-background, #bg-toggle-btn, #glass-settings-btn, #bg-panel, #glass-panel, #run-panel';

window.liquidGlass = (strength, dispersion) => {
    document.querySelectorAll(targets).forEach(node => {
        const options = {
            strength,
            dispersion,
            bezel: Number(node.dataset.bezel) || 22
        };

        const lens = lenses.get(node);
        if (lens) {
            lens.update(options);
        } else {
            lenses.set(node, refract(node, options));
        }
    });
};
})();