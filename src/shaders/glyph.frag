#version 330 core

in vec2 v_uv;
out vec4 frag_color;

uniform float u_time;
uniform float u_seed;
uniform float u_chaos_clock;
uniform float u_hue;
uniform float u_char;
uniform vec2 u_resolution;
uniform float u_flash;

// --- procedural hash ---

float hash(vec2 p) {
    p = fract(p * vec2(443.897, 441.423));
    p += dot(p, p.yx + 19.19);
    return fract(p.x * p.y);
}

// --- 5x7 bitmap font ---
// Each character is a 5-wide x 7-tall pixel grid.
// Each row is a 5-bit integer: bit4=left, bit0=right.

float glyph_line(int ch, int row) {

    // Space
    if (ch == 32) return 0.0;

    // Digits 0-9
    if (ch == 48) { int d[7] = int[7](14,17,19,21,25,17,14); return float(d[row]); }
    if (ch == 49) { int d[7] = int[7](4,12,4,4,4,4,14); return float(d[row]); }
    if (ch == 50) { int d[7] = int[7](14,17,1,2,4,8,31); return float(d[row]); }
    if (ch == 51) { int d[7] = int[7](31,2,4,2,1,17,14); return float(d[row]); }
    if (ch == 52) { int d[7] = int[7](2,6,10,18,31,2,2); return float(d[row]); }
    if (ch == 53) { int d[7] = int[7](31,16,30,1,1,17,14); return float(d[row]); }
    if (ch == 54) { int d[7] = int[7](6,8,16,30,17,17,14); return float(d[row]); }
    if (ch == 55) { int d[7] = int[7](31,1,2,4,8,8,8); return float(d[row]); }
    if (ch == 56) { int d[7] = int[7](14,17,17,14,17,17,14); return float(d[row]); }
    if (ch == 57) { int d[7] = int[7](14,17,17,15,1,2,12); return float(d[row]); }

    // Uppercase A-Z
    if (ch == 65) { int d[7] = int[7](14,17,17,31,17,17,17); return float(d[row]); }
    if (ch == 66) { int d[7] = int[7](30,17,17,30,17,17,30); return float(d[row]); }
    if (ch == 67) { int d[7] = int[7](14,17,16,16,16,17,14); return float(d[row]); }
    if (ch == 68) { int d[7] = int[7](28,18,17,17,17,18,28); return float(d[row]); }
    if (ch == 69) { int d[7] = int[7](31,16,16,30,16,16,31); return float(d[row]); }
    if (ch == 70) { int d[7] = int[7](31,16,16,30,16,16,16); return float(d[row]); }
    if (ch == 71) { int d[7] = int[7](14,17,16,19,17,17,14); return float(d[row]); }
    if (ch == 72) { int d[7] = int[7](17,17,17,31,17,17,17); return float(d[row]); }
    if (ch == 73) { int d[7] = int[7](14,4,4,4,4,4,14); return float(d[row]); }
    if (ch == 74) { int d[7] = int[7](7,2,2,2,2,18,12); return float(d[row]); }
    if (ch == 75) { int d[7] = int[7](17,18,20,24,20,18,17); return float(d[row]); }
    if (ch == 76) { int d[7] = int[7](16,16,16,16,16,16,31); return float(d[row]); }
    if (ch == 77) { int d[7] = int[7](17,27,21,21,17,17,17); return float(d[row]); }
    if (ch == 78) { int d[7] = int[7](17,17,25,21,19,17,17); return float(d[row]); }
    if (ch == 79) { int d[7] = int[7](14,17,17,17,17,17,14); return float(d[row]); }
    if (ch == 80) { int d[7] = int[7](30,17,17,30,16,16,16); return float(d[row]); }
    if (ch == 81) { int d[7] = int[7](14,17,17,17,21,18,13); return float(d[row]); }
    if (ch == 82) { int d[7] = int[7](30,17,17,30,20,18,17); return float(d[row]); }
    if (ch == 83) { int d[7] = int[7](14,17,16,14,1,17,14); return float(d[row]); }
    if (ch == 84) { int d[7] = int[7](31,4,4,4,4,4,4); return float(d[row]); }
    if (ch == 85) { int d[7] = int[7](17,17,17,17,17,17,14); return float(d[row]); }
    if (ch == 86) { int d[7] = int[7](17,17,17,17,10,10,4); return float(d[row]); }
    if (ch == 87) { int d[7] = int[7](17,17,17,21,21,27,17); return float(d[row]); }
    if (ch == 88) { int d[7] = int[7](17,17,10,4,10,17,17); return float(d[row]); }
    if (ch == 89) { int d[7] = int[7](17,17,10,4,4,4,4); return float(d[row]); }
    if (ch == 90) { int d[7] = int[7](31,1,2,4,8,16,31); return float(d[row]); }

    // Punctuation
    if (ch == 33) { int d[7] = int[7](4,4,4,4,4,0,4); return float(d[row]); }  // !
    if (ch == 63) { int d[7] = int[7](14,17,1,2,4,0,4); return float(d[row]); } // ?
    if (ch == 46) { int d[7] = int[7](0,0,0,0,0,0,4); return float(d[row]); }   // .
    if (ch == 44) { int d[7] = int[7](0,0,0,0,0,4,8); return float(d[row]); }   // ,
    if (ch == 45) { int d[7] = int[7](0,0,0,14,0,0,0); return float(d[row]); }  // -
    if (ch == 39) { int d[7] = int[7](4,4,0,0,0,0,0); return float(d[row]); }   // '
    if (ch == 58) { int d[7] = int[7](0,4,0,0,0,4,0); return float(d[row]); }   // :
    if (ch == 47) { int d[7] = int[7](1,1,2,4,8,16,16); return float(d[row]); } // /

    // Unknown character: filled block
    return 31.0;
}

float get_glyph(vec2 uv, int ch) {
    // Map UV (0-1) to 5x7 grid with padding
    vec2 glyph_uv = (uv - 0.15) / 0.7;
    if (glyph_uv.x < 0.0 || glyph_uv.x > 1.0 || glyph_uv.y < 0.0 || glyph_uv.y > 1.0)
        return 0.0;

    int col = int(glyph_uv.x * 5.0);
    // Flip Y: OpenGL UV origin is bottom-left, but font rows are top-to-bottom
    int row = int((1.0 - glyph_uv.y) * 7.0);
    col = clamp(col, 0, 4);
    row = clamp(row, 0, 6);

    float bits = glyph_line(ch, row);
    int bit_index = 4 - col;  // bit4 = leftmost column
    return float(int(bits) >> bit_index & 1);
}

// --- HSV to RGB ---

vec3 hsv2rgb(vec3 c) {
    vec3 p = abs(fract(c.xxx + vec3(1.0, 2.0/3.0, 1.0/3.0)) * 6.0 - 3.0);
    return c.z * mix(vec3(1.0), clamp(p - 1.0, 0.0, 1.0), c.y);
}

void main() {
    vec2 uv = v_uv;
    int ch = int(u_char);
    float t = u_time;
    float seed = u_seed;

    // --- Horizontal band displacement (TV roll) ---
    float band_id = floor(uv.y * 10.0);
    float band_active = step(0.8 - u_chaos_clock * 0.4,
                             hash(vec2(band_id, floor(t * 6.0) + seed)));
    float band_shift = (hash(vec2(band_id, floor(t * 12.0))) - 0.5)
                       * 0.1 * u_chaos_clock * band_active;

    // --- Block glitch (rectangular region displacement) ---
    vec2 glitch_uv = uv;
    glitch_uv.x += band_shift;

    if (u_chaos_clock > 0.2) {
        float block_time = floor(t * 8.0);
        for (int i = 0; i < 4; i++) {
            float block_seed = hash(vec2(block_time, float(i) + seed));
            if (block_seed > 1.0 - u_chaos_clock * 0.3) {
                float bx = hash(vec2(float(i) * 7.0, block_time));
                float by = hash(vec2(float(i) * 13.0, block_time));
                float bw = 0.1 + hash(vec2(float(i) * 3.0, block_time)) * 0.3;
                float bh = 0.05 + hash(vec2(float(i) * 5.0, block_time)) * 0.15;

                if (uv.x > bx && uv.x < bx + bw && uv.y > by && uv.y < by + bh) {
                    float shift = (hash(vec2(block_time, float(i) * 17.0)) - 0.5) * 0.2;
                    glitch_uv.x += shift;
                }
            }
        }
    }

    // --- Glitch: RGB channel split (escalates with chaos) ---
    float split_amt = (0.015 + 0.01 * sin(t * 3.7 + seed * 10.0))
                      * (1.0 + u_chaos_clock * 4.0);
    vec2 offset_r = vec2(split_amt * sin(t * 5.1 + seed), split_amt * cos(t * 3.3));
    vec2 offset_b = vec2(-split_amt * cos(t * 4.7), split_amt * sin(t * 6.1 + seed));

    float glyph_r = get_glyph(glitch_uv + offset_r, ch);
    float glyph_g = get_glyph(glitch_uv, ch);
    float glyph_b = get_glyph(glitch_uv + offset_b, ch);

    // --- Base color from hue + neon palette blend ---
    vec3 base_color = hsv2rgb(vec3(u_hue / 6.2832, 0.9, 1.0));

    // Neon palette (thisisnotavirus-inspired)
    vec3 neon_colors[5] = vec3[5](
        vec3(0.0, 1.0, 1.0),     // cyan
        vec3(1.0, 0.0, 1.0),     // magenta
        vec3(0.8, 1.0, 0.0),     // lime
        vec3(1.0, 0.843, 0.0),   // gold
        vec3(0.541, 0.169, 0.886) // blue-violet
    );
    float neon_idx = fract(u_hue / 6.2832 * 5.0 + seed * 0.1);
    int ni = int(floor(neon_idx * 5.0)) % 5;
    int ni2 = (ni + 1) % 5;
    vec3 neon_col = mix(neon_colors[ni], neon_colors[ni2], fract(neon_idx * 5.0));
    base_color = mix(base_color, neon_col, u_chaos_clock * 0.5);

    vec3 col = vec3(
        glyph_r * base_color.r,
        glyph_g * base_color.g,
        glyph_b * base_color.b
    );

    // --- Scanlines (deepen with chaos) ---
    float scan_base = 0.9 - u_chaos_clock * 0.2;
    float scan_depth = 0.1 + u_chaos_clock * 0.2;
    float scanline = scan_base + scan_depth * sin((uv.y * u_resolution.y * 1.5) + t * 5.0 + seed * 20.0);
    col *= scanline;

    // --- Colored static noise (TVStaticLoading-inspired, escalates with chaos) ---
    float noise_intensity = min(0.3, (0.05 + 0.08 * sin(t * 2.3 + seed * 7.0))
                                     * (1.0 + u_chaos_clock * 3.0));
    float noise_val = hash(uv * u_resolution + vec2(t * 100.0, seed));
    float is_color_static = step(0.85, hash(uv * u_resolution + vec2(t * 101.0, seed + 1.0)));
    vec3 noise_color = mix(
        vec3(noise_val),
        vec3(hash(uv * u_resolution + vec2(t * 102.0, seed)),
             hash(uv * u_resolution + vec2(t * 103.0, seed)),
             hash(uv * u_resolution + vec2(t * 104.0, seed))),
        is_color_static * u_chaos_clock
    ) * noise_intensity;
    col += noise_color;

    // --- Brightness flicker (wilder with chaos) ---
    float flick_base = 0.85 - u_chaos_clock * 0.2;
    float flick_depth = 0.15 + u_chaos_clock * 0.2;
    float flicker = flick_base + flick_depth * sin(t * 8.0 + seed * 13.0)
                                             * sin(t * 13.0 + seed * 5.0);
    col *= flicker;

    // --- Slight background glow so the TV isn't fully black ---
    float bg = 0.08 + 0.04 * sin(t * 1.5 + seed);
    col = max(col, vec3(bg) * base_color);

    // --- CRT vignette (strengthens with chaos) ---
    float vig = 1.0 - (0.3 + u_chaos_clock * 0.15) * length(uv - 0.5);
    col *= vig;

    // White flash at high chaos
    if (u_chaos_clock > 0.7) {
        float flash = hash(vec2(floor(t * 60.0), 0.0));
        if (flash < 0.03) col = vec3(1.0);
    }

    col = mix(col, vec3(1.0), u_flash);
    frag_color = vec4(col, 1.0);
}
