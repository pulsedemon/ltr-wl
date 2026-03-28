#version 330 core

in vec2 v_uv;
out vec4 frag_color;

uniform float u_time;
uniform float u_seed;
uniform float u_chaos;
uniform float u_chaos_clock;
uniform float u_hue;
uniform vec2 u_resolution;

// --- hash-based noise (no textures needed at 128x128) ---

float hash(vec3 p) {
    p = fract(p * vec3(443.897, 441.423, 437.195));
    p += dot(p, p.yzx + 19.19);
    return fract((p.x + p.y) * p.z);
}

float noise(vec3 p) {
    vec3 i = floor(p);
    vec3 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);  // smoothstep

    return mix(
        mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x),
            mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y),
        mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x),
            mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y),
        f.z
    );
}

float fbm(vec3 p, int octaves) {
    float value = 0.0;
    float amp = 0.5;
    float freq = 1.0;
    for (int i = 0; i < octaves; i++) {
        value += amp * noise(p * freq);
        freq *= 2.17;
        amp *= 0.5;
    }
    return value;
}

// --- SDF primitives ---

float sdSphere(vec3 p, float r) {
    return length(p) - r;
}

float sdTorus(vec3 p, vec2 t) {
    vec2 q = vec2(length(p.xz) - t.x, p.y);
    return length(q) - t.y;
}

// --- HSV to RGB ---

vec3 hsv2rgb(vec3 c) {
    vec3 p = abs(fract(c.xxx + vec3(1.0, 2.0/3.0, 1.0/3.0)) * 6.0 - 3.0);
    return c.z * mix(vec3(1.0), clamp(p - 1.0, 0.0, 1.0), c.y);
}

// --- raymarching ---

float map(vec3 p) {
    float t = u_time;
    float s = u_seed;

    // Rotate space
    float a = t * 0.5 + s;
    mat2 rot = mat2(cos(a), -sin(a), sin(a), cos(a));
    p.xz *= rot;
    p.xy *= rot;

    // Displace with noise (escalates with chaos clock)
    float n = fbm(p * 2.0 + vec3(s, t * 0.3, s * 0.7), 5)
              * (0.15 + u_chaos * (1.0 + u_chaos_clock * 2.0));

    // Combine primitives
    float d1 = sdSphere(p, 0.8 + 0.2 * sin(t * 1.3)) + n * 0.4;
    float d2 = sdTorus(p, vec2(0.6 + 0.1 * sin(t * 0.9), 0.15 + 0.05 * sin(t * 2.1))) + n * 0.3;

    return min(d1, d2);
}

vec3 calcNormal(vec3 p) {
    vec2 e = vec2(0.002, 0.0);
    return normalize(vec3(
        map(p + e.xyy) - map(p - e.xyy),
        map(p + e.yxy) - map(p - e.yxy),
        map(p + e.yyx) - map(p - e.yyx)
    ));
}

void main() {
    vec2 uv = (v_uv * 2.0 - 1.0);
    uv.x *= u_resolution.x / u_resolution.y;

    // Camera with wobble (escalates with chaos clock)
    float wobble_freq = 0.4 * (1.0 + u_chaos_clock);
    float ct = u_time * wobble_freq;
    float orbit_scale = 1.0 + u_chaos_clock * 0.5;
    vec3 ro = vec3(
        2.0 * orbit_scale * sin(ct + u_seed),
        1.0 * orbit_scale * sin(ct * 0.7),
        2.0 * orbit_scale * cos(ct)
    );
    vec3 target = vec3(0.0);
    vec3 fwd = normalize(target - ro);
    vec3 right = normalize(cross(vec3(0, 1, 0), fwd));
    vec3 up = cross(fwd, right);
    vec3 rd = normalize(fwd + uv.x * right + uv.y * up);

    // March
    float t = 0.0;
    float d;
    bool hit = false;
    for (int i = 0; i < 80; i++) {
        vec3 p = ro + rd * t;
        d = map(p);
        if (d < 0.001) { hit = true; break; }
        if (t > 10.0) break;
        t += d;
    }

    vec3 col;
    if (hit) {
        vec3 p = ro + rd * t;
        vec3 n = calcNormal(p);

        // Lighting
        vec3 light = normalize(vec3(sin(u_time), 1.0, cos(u_time * 0.7)));
        float diff = max(dot(n, light), 0.0);
        float spec = pow(max(dot(reflect(-light, n), -rd), 0.0), 16.0);
        float ao = 0.5 + 0.5 * fbm(p * 4.0 + u_seed, 3);

        // Color cycling (hue shifts faster with chaos)
        float hue_val = fract(u_hue / 6.2832 + fbm(p * 3.0, 3) * 0.5 + t * 0.1
                              + u_chaos_clock * 0.3);
        col = hsv2rgb(vec3(hue_val, 0.8 + u_chaos_clock * 0.2, 0.95));
        col *= (diff * 0.7 + 0.3) * ao;
        col += spec * vec3(1.0, 0.9, 0.8) * 0.5;

        // Jitter / post distortion (escalates with chaos)
        float jitter_amp = 0.03 * (1.0 + u_chaos_clock * 3.0);
        col += jitter_amp * sin(vec3(uv.x * 50.0 + u_time * 10.0,
                                     uv.y * 60.0 - u_time * 8.0,
                                     (uv.x + uv.y) * 40.0));
    } else {
        // Background: dark with noise
        float bg_noise = fbm(vec3(uv * 3.0, u_time * 0.2 + u_seed), 4);
        float hue_bg = fract(u_hue / 6.2832 + 0.5);
        col = hsv2rgb(vec3(hue_bg, 0.7, 0.05 + bg_noise * 0.4));
    }

    // Vignette
    float vig = 1.0 - 0.25 * length(v_uv - 0.5);
    col *= vig;

    // White flash at high chaos
    if (u_chaos_clock > 0.7) {
        float flash = hash(vec3(floor(u_time * 60.0), 0.0, 0.0));
        if (flash < 0.03) col = vec3(1.0);
    }

    frag_color = vec4(col, 1.0);
}
