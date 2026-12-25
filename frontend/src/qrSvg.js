// Minimal offline ISO/IEC 18004 QR Code encoder (Byte mode, ECC Level L, Versions 1-4).
// Supports ASCII URLs up to 78 bytes (e.g. "http://192.168.137.1:8766/play") with zero
// external packages or internet calls.

const VERSION_SPECS = [
  // version, size, dataCodewords, ecCodewords, alignmentCenters
  { version: 1, size: 21, data: 19, ec: 7, align: [] },
  { version: 2, size: 25, data: 34, ec: 10, align: [6, 18] },
  { version: 3, size: 29, data: 55, ec: 15, align: [6, 22] },
  { version: 4, size: 33, data: 80, ec: 20, align: [6, 26] },
];

// GF(256) with primitive polynomial x^8 + x^4 + x^3 + x^2 + 1 (0x11d)
const GF_EXP = new Uint8Array(512);
const GF_LOG = new Uint8Array(256);
{
  let x = 1;
  for (let i = 0; i < 255; i++) {
    GF_EXP[i] = x;
    GF_LOG[x] = i;
    x <<= 1;
    if (x & 0x100) x ^= 0x11d;
  }
  for (let i = 255; i < 512; i++) GF_EXP[i] = GF_EXP[i - 255];
}

function gfMul(a, b) {
  if (a === 0 || b === 0) return 0;
  return GF_EXP[GF_LOG[a] + GF_LOG[b]];
}

function rsGenerator(degree) {
  let poly = [1];
  for (let i = 0; i < degree; i++) {
    const next = new Array(poly.length + 1).fill(0);
    const factor = GF_EXP[i];
    for (let j = 0; j < poly.length; j++) {
      next[j] ^= poly[j];
      next[j + 1] ^= gfMul(poly[j], factor);
    }
    poly = next;
  }
  return poly;
}

function rsRemainder(data, ecCount) {
  const gen = rsGenerator(ecCount);
  const rem = new Array(ecCount).fill(0);
  for (const byte of data) {
    const factor = byte ^ rem.shift();
    rem.push(0);
    for (let i = 0; i < ecCount; i++) {
      rem[i] ^= gfMul(gen[i + 1], factor);
    }
  }
  return rem;
}

function encodeBytes(text) {
  const bytes = Array.from(new TextEncoder().encode(text));
  const spec = VERSION_SPECS.find((item) => bytes.length <= item.data - 2);
  if (!spec) throw new RangeError("QR text exceeds supported Version 4 capacity (78 bytes).");

  const bits = [];
  const pushBits = (val, count) => {
    for (let i = count - 1; i >= 0; i--) bits.push((val >> i) & 1);
  };
  pushBits(0b0100, 4);             // Byte mode
  pushBits(bytes.length, 8);       // Character count (8 bits for versions 1-9)
  for (const b of bytes) pushBits(b, 8);

  const capacityBits = spec.data * 8;
  const term = Math.min(4, capacityBits - bits.length);
  for (let i = 0; i < term; i++) bits.push(0);
  while (bits.length % 8 !== 0) bits.push(0);

  const codewords = [];
  for (let i = 0; i < bits.length; i += 8) {
    let val = 0;
    for (let j = 0; j < 8; j++) val = (val << 1) | bits[i + j];
    codewords.push(val);
  }
  const pads = [0xec, 0x11];
  let padIdx = 0;
  while (codewords.length < spec.data) {
    codewords.push(pads[padIdx++ & 1]);
  }
  const ec = rsRemainder(codewords, spec.ec);
  return { spec, allCodewords: codewords.concat(ec) };
}

function formatBits(mask) {
  // ECC Level L = 01, combined with 3-bit mask -> 5-bit data, BCH(15, 5) + XOR 0x5412
  const data = (0b01 << 3) | mask;
  let rem = data << 10;
  for (let i = 14; i >= 10; i--) {
    if ((rem >> i) & 1) rem ^= 0x537 << (i - 10);
  }
  return ((data << 10) | rem) ^ 0x5412;
}

function placeFinder(grid, isFunc, top, left) {
  const n = grid.length;
  for (let dy = -1; dy <= 7; dy++) {
    for (let dx = -1; dx <= 7; dx++) {
      const y = top + dy;
      const x = left + dx;
      if (y < 0 || y >= n || x < 0 || x >= n) continue;
      const on = (dy >= 0 && dy <= 6 && dx >= 0 && dx <= 6) && (
        dy === 0 || dy === 6 || dx === 0 || dx === 6 ||
        (dy >= 2 && dy <= 4 && dx >= 2 && dx <= 4)
      );
      grid[y][x] = on ? 1 : 0;
      isFunc[y][x] = true;
    }
  }
}

function placeAlignment(grid, isFunc, cy, cx) {
  for (let dy = -2; dy <= 2; dy++) {
    for (let dx = -2; dx <= 2; dx++) {
      const dist = Math.max(Math.abs(dy), Math.abs(dx));
      grid[cy + dy][cx + dx] = dist !== 1 ? 1 : 0;
      isFunc[cy + dy][cx + dx] = true;
    }
  }
}

export function createQrMatrix(text) {
  const { spec, allCodewords } = encodeBytes(text);
  const n = spec.size;
  const grid = Array.from({ length: n }, () => new Uint8Array(n));
  const isFunc = Array.from({ length: n }, () => new Array(n).fill(false));

  placeFinder(grid, isFunc, 0, 0);
  placeFinder(grid, isFunc, 0, n - 7);
  placeFinder(grid, isFunc, n - 7, 0);

  // Timing patterns
  for (let i = 8; i < n - 8; i++) {
    const bit = i % 2 === 0 ? 1 : 0;
    grid[6][i] = bit;
    isFunc[6][i] = true;
    grid[i][6] = bit;
    isFunc[i][6] = true;
  }

  // Alignment patterns (versions 2-4)
  for (const cy of spec.align) {
    for (const cx of spec.align) {
      if ((cy === 6 && cx === 6) || (cy === 6 && cx === n - 7) || (cy === n - 7 && cx === 6)) continue;
      placeAlignment(grid, isFunc, cy, cx);
    }
  }

  // Reserve format info cells + dark module
  for (let i = 0; i <= 8; i++) {
    if (i !== 6) {
      isFunc[8][i] = true;
      isFunc[i][8] = true;
    }
  }
  for (let i = 0; i < 8; i++) {
    isFunc[8][n - 1 - i] = true;
    isFunc[n - 1 - i][8] = true;
  }
  grid[n - 8][8] = 1;
  isFunc[n - 8][8] = true;

  // Place data + EC bits in zigzag columns right-to-left
  const stream = [];
  for (const cw of allCodewords) {
    for (let b = 7; b >= 0; b--) stream.push((cw >> b) & 1);
  }
  let idx = 0;
  let upward = true;
  for (let right = n - 1; right >= 1; right -= 2) {
    if (right === 6) right = 5;
    for (let step = 0; step < n; step++) {
      const y = upward ? n - 1 - step : step;
      for (let colOffset = 0; colOffset < 2; colOffset++) {
        const x = right - colOffset;
        if (!isFunc[y][x]) {
          grid[y][x] = idx < stream.length ? stream[idx++] : 0;
        }
      }
    }
    upward = !upward;
  }

  // Apply mask 0: (y + x) % 2 === 0 (clean balanced pattern for short URLs)
  const mask = 0;
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) {
      if (!isFunc[y][x] && (y + x) % 2 === 0) {
        grid[y][x] ^= 1;
      }
    }
  }

  // Write format bits
  const fmt = formatBits(mask);
  const topLeftCoords = [
    [8, 0], [8, 1], [8, 2], [8, 3], [8, 4], [8, 5], [8, 7], [8, 8],
    [7, 8], [5, 8], [4, 8], [3, 8], [2, 8], [1, 8], [0, 8],
  ];
  for (let i = 0; i < 15; i++) {
    const bit = (fmt >> (14 - i)) & 1;
    const [y, x] = topLeftCoords[i];
    grid[y][x] = bit;
    if (i < 7) grid[n - 1 - i][8] = bit;
    else grid[8][n - 15 + i] = bit;
  }

  return Array.from(grid, (row) => Array.from(row));
}
