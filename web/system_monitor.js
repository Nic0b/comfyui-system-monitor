import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

function colorForValue(value, low, high) {
    if (value == null) return "#888";
    if (value < low) return "#4ade80";   // green
    if (value < high) return "#facc15";  // yellow
    return "#f87171";                     // red
}

function formatTemp(val) {
    return val != null ? `${Math.round(val)}°` : "—";
}

function formatPercent(val) {
    return val != null ? `${Math.round(val)}%` : "—";
}

function formatMem(used, total, unit) {
    if (used == null || total == null) return "—";
    return `${used}/${total}${unit}`;
}

function createStatBlock(label, valueId) {
    const block = document.createElement("div");
    block.style.cssText = "display:flex;flex-direction:column;align-items:center;gap:1px;min-width:48px;";

    const valEl = document.createElement("span");
    valEl.id = `sysmon-${valueId}`;
    valEl.style.cssText = "font-size:11px;font-weight:600;font-family:monospace;line-height:1;";
    valEl.textContent = "—";

    const lblEl = document.createElement("span");
    lblEl.style.cssText = "font-size:9px;opacity:0.6;text-transform:uppercase;line-height:1;";
    lblEl.textContent = label;

    block.appendChild(valEl);
    block.appendChild(lblEl);
    return block;
}

function createSeparator() {
    const sep = document.createElement("div");
    sep.style.cssText = "width:1px;height:20px;background:rgba(255,255,255,0.15);margin:0 2px;";
    return sep;
}

app.registerExtension({
    name: "comfyui.system-monitor",

    async setup() {
        // Create the monitor container
        const container = document.createElement("div");
        container.id = "system-monitor";
        container.style.cssText = `
            display: flex;
            align-items: center;
            gap: 6px;
            padding: 3px 10px;
            border-radius: 6px;
            background: rgba(0,0,0,0.25);
            border: 1px solid rgba(255,255,255,0.08);
            color: #e5e5e5;
            user-select: none;
            cursor: default;
        `;

        // CPU section
        container.appendChild(createStatBlock("CPU", "cpu"));
        container.appendChild(createStatBlock("C.Tmp", "cpu-temp"));
        container.appendChild(createSeparator());

        // Memory section
        container.appendChild(createStatBlock("RAM", "mem"));
        container.appendChild(createSeparator());

        // GPU section
        container.appendChild(createStatBlock("GPU", "gpu"));
        container.appendChild(createStatBlock("G.Tmp", "gpu-temp"));
        container.appendChild(createStatBlock("VRAM", "vram"));
        container.appendChild(createStatBlock("V.Tmp", "vram-temp"));
        container.appendChild(createSeparator());

        // Power & Fan
        container.appendChild(createStatBlock("PWR", "power"));
        container.appendChild(createStatBlock("FAN", "fan"));

        // Insert into top bar
        const insertMonitor = () => {
            const menuEl = app.menu?.element;
            if (menuEl) {
                // Insert before the settings group (last items)
                const settingsGroup = app.menu?.settingsGroup?.element;
                if (settingsGroup) {
                    settingsGroup.before(container);
                } else {
                    menuEl.appendChild(container);
                }
                return true;
            }

            // Fallback: try to find the menu bar in DOM
            const bar = document.querySelector(".comfyui-menu");
            if (bar) {
                bar.appendChild(container);
                return true;
            }
            return false;
        };

        if (!insertMonitor()) {
            // Retry after a short delay if menu not ready
            setTimeout(insertMonitor, 1000);
        }

        // Update function
        const update = async () => {
            try {
                const res = await api.fetchApi("/system-monitor/stats");
                if (!res.ok) return;
                const d = await res.json();

                const set = (id, text, color) => {
                    const el = document.getElementById(`sysmon-${id}`);
                    if (el) {
                        el.textContent = text;
                        if (color) el.style.color = color;
                    }
                };

                // CPU
                set("cpu", formatPercent(d.cpu_percent), colorForValue(d.cpu_percent, 50, 85));
                set("cpu-temp", formatTemp(d.cpu_temp), colorForValue(d.cpu_temp, 60, 80));

                // Memory
                const memText = d.mem_used_gb != null
                    ? `${d.mem_used_gb}/${d.mem_total_gb}G`
                    : "—";
                set("mem", memText, colorForValue(d.mem_percent, 60, 85));

                // GPU
                set("gpu", formatPercent(d.gpu_util), colorForValue(d.gpu_util, 50, 90));
                set("gpu-temp", formatTemp(d.gpu_temp), colorForValue(d.gpu_temp, 65, 85));

                // VRAM
                if (d.vram_used_mb != null && d.vram_total_mb != null) {
                    const usedG = (d.vram_used_mb / 1024).toFixed(1);
                    const totalG = (d.vram_total_mb / 1024).toFixed(1);
                    const vramPct = (d.vram_used_mb / d.vram_total_mb) * 100;
                    set("vram", `${usedG}/${totalG}G`, colorForValue(vramPct, 60, 85));
                }

                // VRAM temp
                set("vram-temp", formatTemp(d.vram_temp), colorForValue(d.vram_temp, 80, 95));

                // Power & Fan
                if (d.power_w != null) {
                    set("power", `${Math.round(d.power_w)}W`, colorForValue(d.power_w, 200, 300));
                }
                set("fan", formatPercent(d.fan_percent), colorForValue(d.fan_percent, 50, 80));

            } catch (e) {
                // Silently ignore fetch errors
            }
        };

        // Poll every 2 seconds
        update();
        setInterval(update, 2000);
    },
});
