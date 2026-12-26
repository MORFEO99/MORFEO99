#!/usr/bin/env python3
"""
Generador de tarjetas SVG animadas de estadísticas de GitHub para MORFEO99.
Estética: Cyber Technology Premium (100% autocontenido, sin dependencias externas).
"""

import json
import os
import sys
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

PALETTE = [
    "#00D9FF",  # Cian neón
    "#0066FF",  # Azul eléctrico
    "#7C3AED",  # Violeta tecnológico
    "#38BDF8",  # Cian suave
    "#818CF8",  # Índigo
    "#10B981",  # Esmeralda tech
]

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name
        description
        url
        pushedAt
        stargazerCount
        forkCount
        primaryLanguage { name color }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def fetch_stats(username: str, token: str) -> dict:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "MORFEO99-Stats-Generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")
    return data


def parse_user_metrics(raw: dict) -> dict:
    user = raw["data"]["user"]
    repos_node = user["repositories"]
    nodes = repos_node["nodes"]
    cc = user["contributionsCollection"]
    cal = cc["contributionCalendar"]

    total_stars = sum(n.get("stargazerCount", 0) for n in nodes)
    total_forks = sum(n.get("forkCount", 0) for n in nodes)

    lang_bytes = defaultdict(int)
    for repo in nodes:
        for edge in repo.get("languages", {}).get("edges", []):
            name = edge["node"]["name"]
            size = edge["size"]
            lang_bytes[name] += size

    total_bytes = sum(lang_bytes.values()) or 1
    top_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)[:6]
    langs = [
        {"name": name, "bytes": size, "pct": round((size / total_bytes) * 100, 1)}
        for name, size in top_langs
    ]

    # Agrupar contribuciones por semana (últimas 18 semanas)
    weeks = []
    for w in cal.get("weeks", []):
        days = w.get("contributionDays", [])
        if not days:
            continue
        weeks.append({
            "date": days[0]["date"],
            "count": sum(d["contributionCount"] for d in days),
        })
    recent_weeks = weeks[-18:] if len(weeks) >= 18 else weeks

    # Días totales activos en el año
    active_days = sum(
        1
        for w in cal.get("weeks", [])
        for d in w.get("contributionDays", [])
        if d["contributionCount"] > 0
    )

    # Repositorios públicos más recientes (excluye el propio repo de perfil)
    recent_repos = []
    for n in nodes:
        name = n.get("name", "")
        if not name or name.lower() == user["login"].lower():
            continue
        prim = n.get("primaryLanguage") or {}
        recent_repos.append({
            "name": name,
            "description": (n.get("description") or "").strip(),
            "url": n.get("url") or f"https://github.com/{user['login']}/{name}",
            "pushed_at": (n.get("pushedAt") or "")[:10],
            "language": prim.get("name") or "—",
        })
    recent_repos = recent_repos[:6]

    return {
        "login": user["login"],
        "followers": user["followers"]["totalCount"],
        "public_repos": repos_node["totalCount"],
        "stars": total_stars,
        "forks": total_forks,
        "total_contributions": cal["totalContributions"],
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
        "issues": cc["totalIssueContributions"],
        "active_days": active_days,
        "langs": langs,
        "recent_weeks": recent_weeks,
        "recent_repos": recent_repos,
        "updated_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
    }


def render_overview_svg(m: dict) -> str:
    login = escape(m["login"])
    updated = escape(m["updated_at"])
    # Anillo decorativo basado en actividad
    contrib_ring = min(100, max(18, int((m["total_contributions"] / 200) * 100)))
    circumference = 2 * 3.14159 * 48  # ~301.59
    target_offset = round(circumference * (1 - contrib_ring / 100), 1)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 250" width="600" height="250" role="img" aria-label="Telemetría de GitHub de {login}">
  <defs>
    <linearGradient id="bgOv" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#060A14"/>
      <stop offset="55%" stop-color="#080C16"/>
      <stop offset="100%" stop-color="#0D1117"/>
    </linearGradient>
    <linearGradient id="energyOv" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#0066FF"/>
      <stop offset="50%" stop-color="#00D9FF"/>
      <stop offset="100%" stop-color="#7C3AED"/>
    </linearGradient>
    <linearGradient id="scanOv" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#00D9FF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#00D9FF" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="#7C3AED" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="haloOv" cx="84%" cy="52%" r="42%">
      <stop offset="0%" stop-color="#0066FF" stop-opacity="0.22"/>
      <stop offset="60%" stop-color="#00D9FF" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#080C16" stop-opacity="0"/>
    </radialGradient>
    <pattern id="gridOv" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="#00D9FF" stroke-opacity="0.045" stroke-width="0.7"/>
    </pattern>
    <filter id="glowOv" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="3" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <clipPath id="clipOv">
      <rect x="0" y="0" width="600" height="250" rx="14"/>
    </clipPath>
  </defs>

  <g clip-path="url(#clipOv)">
    <rect width="600" height="250" fill="url(#bgOv)"/>
    <rect width="600" height="250" fill="url(#gridOv)"/>
    <rect width="600" height="250" fill="url(#haloOv)"/>
    <rect x="0" y="0" width="600" height="2.5" fill="url(#energyOv)"/>

    <!-- Animated energy pulse across top border -->
    <rect x="-180" y="0" width="180" height="2.5" fill="url(#scanOv)">
      <animate attributeName="x" from="-180" to="620" dur="4.2s" repeatCount="indefinite"/>
    </rect>

    <!-- Header -->
    <circle cx="28" cy="30" r="3.5" fill="#00D9FF" filter="url(#glowOv)">
      <animate attributeName="opacity" values="1;0.3;1" dur="2.2s" repeatCount="indefinite"/>
    </circle>
    <text x="40" y="34" fill="#00D9FF" font-family="Consolas, 'JetBrains Mono', monospace" font-size="11" font-weight="600" letter-spacing="1.6">TELEMETRÍA // {login}</text>
    <text x="572" y="34" text-anchor="end" fill="#64748B" font-family="Consolas, 'JetBrains Mono', monospace" font-size="9.5" letter-spacing="0.6">LIVE · {updated}</text>
    <line x1="24" y1="48" x2="576" y2="48" stroke="#1E293B" stroke-width="1"/>

    <!-- Left KPI Grid (2x2) -->
    <g transform="translate(24, 66)">
      <!-- KPI 1: Commits -->
      <rect x="0" y="0" width="174" height="70" rx="10" fill="#0D1424" fill-opacity="0.9" stroke="#1E293B" stroke-width="1"/>
      <rect x="0" y="14" width="3" height="42" rx="1.5" fill="#00D9FF"/>
      <text x="16" y="26" fill="#8B949E" font-family="'Segoe UI', Inter, Roboto, sans-serif" font-size="11" font-weight="500">Commits (último año)</text>
      <text x="16" y="54" fill="#F5F7FA" font-family="Consolas, 'JetBrains Mono', monospace" font-size="24" font-weight="700">{m["commits"]}</text>

      <!-- KPI 2: Public Repos -->
      <rect x="186" y="0" width="174" height="70" rx="10" fill="#0D1424" fill-opacity="0.9" stroke="#1E293B" stroke-width="1"/>
      <rect x="186" y="14" width="3" height="42" rx="1.5" fill="#0066FF"/>
      <text x="202" y="26" fill="#8B949E" font-family="'Segoe UI', Inter, Roboto, sans-serif" font-size="11" font-weight="500">Repositorios públicos</text>
      <text x="202" y="54" fill="#F5F7FA" font-family="Consolas, 'JetBrains Mono', monospace" font-size="24" font-weight="700">{m["public_repos"]}</text>

      <!-- KPI 3: Active Days -->
      <rect x="0" y="82" width="174" height="70" rx="10" fill="#0D1424" fill-opacity="0.9" stroke="#1E293B" stroke-width="1"/>
      <rect x="0" y="96" width="3" height="42" rx="1.5" fill="#7C3AED"/>
      <text x="16" y="108" fill="#8B949E" font-family="'Segoe UI', Inter, Roboto, sans-serif" font-size="11" font-weight="500">Días activos (año)</text>
      <text x="16" y="136" fill="#F5F7FA" font-family="Consolas, 'JetBrains Mono', monospace" font-size="24" font-weight="700">{m["active_days"]}</text>

      <!-- KPI 4: PRs & Stars -->
      <rect x="186" y="82" width="174" height="70" rx="10" fill="#0D1424" fill-opacity="0.9" stroke="#1E293B" stroke-width="1"/>
      <rect x="186" y="96" width="3" height="42" rx="1.5" fill="#38BDF8"/>
      <text x="202" y="108" fill="#8B949E" font-family="'Segoe UI', Inter, Roboto, sans-serif" font-size="11" font-weight="500">PRs / Estrellas</text>
      <text x="202" y="136" fill="#F5F7FA" font-family="Consolas, 'JetBrains Mono', monospace" font-size="22" font-weight="700">{m["prs"]} <tspan fill="#475569" font-size="16">/</tspan> {m["stars"]}</text>
    </g>

    <!-- Right Animated Telemetry Ring -->
    <g transform="translate(492, 142)">
      <!-- Rotating outer dashed arc -->
      <circle r="64" fill="none" stroke="#00D9FF" stroke-width="0.9" stroke-opacity="0.32" stroke-dasharray="10 8">
        <animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="28s" repeatCount="indefinite"/>
      </circle>
      <!-- Track ring -->
      <circle r="48" fill="none" stroke="#1E293B" stroke-width="7"/>
      <!-- Animated progress ring -->
      <circle r="48" fill="none" stroke="url(#energyOv)" stroke-width="7" stroke-linecap="round"
        stroke-dasharray="{circumference:.1f}" stroke-dashoffset="{target_offset}"
        transform="rotate(-90)" filter="url(#glowOv)">
        <animate attributeName="stroke-dashoffset" from="{circumference:.1f}" to="{target_offset}" dur="1.4s" fill="freeze"/>
      </circle>
      <!-- Center number -->
      <text x="0" y="6" text-anchor="middle" fill="#F5F7FA" font-family="Consolas, 'JetBrains Mono', monospace" font-size="28" font-weight="800">{m["total_contributions"]}</text>
      <text x="0" y="24" text-anchor="middle" fill="#00D9FF" font-family="'Segoe UI', Inter, Roboto, sans-serif" font-size="10" font-weight="600" letter-spacing="1.2">CONTRIB.</text>
    </g>

    <!-- Corner HUD brackets -->
    <path d="M 12 22 L 12 12 L 22 12" fill="none" stroke="#00D9FF" stroke-opacity="0.5" stroke-width="1.3"/>
    <path d="M 578 238 L 588 238 L 588 228" fill="none" stroke="#7C3AED" stroke-opacity="0.5" stroke-width="1.3"/>
    <rect x="0.75" y="0.75" width="598.5" height="248.5" rx="13.5" fill="none" stroke="#1E293B" stroke-width="1.2"/>
  </g>
</svg>
'''


def render_languages_svg(m: dict) -> str:
    login = escape(m["login"])
    langs = m["langs"]
    rows_svg = []
    bar_max_w = 340

    for idx, lang in enumerate(langs):
        y = 70 + idx * 27
        color = PALETTE[idx % len(PALETTE)]
        name = escape(lang["name"])
        pct = lang["pct"]
        width = max(6, round((pct / 100) * bar_max_w, 1))
        dur = round(0.8 + idx * 0.14, 2)
        rows_svg.append(f'''
    <g transform="translate(26, {y})">
      <circle cx="5" cy="7" r="4" fill="{color}"/>
      <text x="18" y="11" fill="#E2E8F0" font-family="'Segoe UI', Inter, Roboto, sans-serif" font-size="12.5" font-weight="600">{name}</text>
      <rect x="148" y="1" width="{bar_max_w}" height="12" rx="6" fill="#131B2E"/>
      <rect x="148" y="1" width="{width}" height="12" rx="6" fill="{color}">
        <animate attributeName="width" from="0" to="{width}" dur="{dur}s" fill="freeze"/>
      </rect>
      <text x="548" y="11" text-anchor="end" fill="#00D9FF" font-family="Consolas, 'JetBrains Mono', monospace" font-size="12" font-weight="600">{pct:.1f}%</text>
    </g>''')

    if not rows_svg:
        rows_svg.append('<text x="300" y="140" text-anchor="middle" fill="#8B949E" font-size="13">Sin datos de lenguajes públicos aún</text>')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 250" width="600" height="250" role="img" aria-label="Lenguajes más utilizados por {login}">
  <defs>
    <linearGradient id="bgLg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#060A14"/>
      <stop offset="55%" stop-color="#080C16"/>
      <stop offset="100%" stop-color="#0D1117"/>
    </linearGradient>
    <linearGradient id="energyLg" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#7C3AED"/>
      <stop offset="50%" stop-color="#0066FF"/>
      <stop offset="100%" stop-color="#00D9FF"/>
    </linearGradient>
    <linearGradient id="scanLg" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#7C3AED" stop-opacity="0"/>
      <stop offset="50%" stop-color="#00D9FF" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="#0066FF" stop-opacity="0"/>
    </linearGradient>
    <pattern id="gridLg" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="#7C3AED" stroke-opacity="0.045" stroke-width="0.7"/>
    </pattern>
    <clipPath id="clipLg">
      <rect x="0" y="0" width="600" height="250" rx="14"/>
    </clipPath>
  </defs>

  <g clip-path="url(#clipLg)">
    <rect width="600" height="250" fill="url(#bgLg)"/>
    <rect width="600" height="250" fill="url(#gridLg)"/>
    <rect x="0" y="0" width="600" height="2.5" fill="url(#energyLg)"/>

    <!-- Animated energy pulse across top border -->
    <rect x="600" y="0" width="180" height="2.5" fill="url(#scanLg)">
      <animate attributeName="x" from="600" to="-180" dur="4.6s" repeatCount="indefinite"/>
    </rect>

    <!-- Header -->
    <circle cx="28" cy="30" r="3.5" fill="#7C3AED">
      <animate attributeName="opacity" values="1;0.35;1" dur="2.5s" repeatCount="indefinite"/>
    </circle>
    <text x="40" y="34" fill="#00D9FF" font-family="Consolas, 'JetBrains Mono', monospace" font-size="11" font-weight="600" letter-spacing="1.6">LENGUAJES MÁS UTILIZADOS</text>
    <text x="572" y="34" text-anchor="end" fill="#64748B" font-family="Consolas, 'JetBrains Mono', monospace" font-size="9.5" letter-spacing="0.6">REPOS PÚBLICOS</text>
    <line x1="24" y1="48" x2="576" y2="48" stroke="#1E293B" stroke-width="1"/>

    {"".join(rows_svg)}

    <!-- Corner HUD brackets -->
    <path d="M 12 22 L 12 12 L 22 12" fill="none" stroke="#7C3AED" stroke-opacity="0.5" stroke-width="1.3"/>
    <path d="M 578 238 L 588 238 L 588 228" fill="none" stroke="#00D9FF" stroke-opacity="0.5" stroke-width="1.3"/>
    <rect x="0.75" y="0.75" width="598.5" height="248.5" rx="13.5" fill="none" stroke="#1E293B" stroke-width="1.2"/>
  </g>
</svg>
'''


def render_activity_svg(m: dict) -> str:
    login = escape(m["login"])
    weeks = m["recent_weeks"] or [{"date": m["updated_at"][:10], "count": 0}]
    n = len(weeks)
    x0, x1 = 56, 1148
    y_top, y_bot = 68, 206
    max_val = max(max(w["count"] for w in weeks), 4)

    pts = []
    for i, w in enumerate(weeks):
        x = x0 + (i / max(1, n - 1)) * (x1 - x0)
        y = y_bot - (w["count"] / max_val) * (y_bot - y_top)
        pts.append((round(x, 1), round(y, 1), w["date"], w["count"]))

    line_d = " ".join(f"{'M' if i == 0 else 'L'} {p[0]} {p[1]}" for i, p in enumerate(pts))
    area_d = f"{line_d} L {pts[-1][0]} {y_bot} L {pts[0][0]} {y_bot} Z"

    # Etiquetas de referencia en Y
    grid_lines = []
    for frac in (0.0, 0.5, 1.0):
        gy = round(y_bot - frac * (y_bot - y_top), 1)
        val = int(round(frac * max_val))
        grid_lines.append(
            f'<line x1="{x0}" y1="{gy}" x2="{x1}" y2="{gy}" stroke="#1E293B" stroke-width="1" stroke-dasharray="4 6"/>'
            f'<text x="{x0 - 12}" y="{gy + 4}" text-anchor="end" fill="#64748B" font-family="Consolas, monospace" font-size="10">{val}</text>'
        )

    # Puntos y etiquetas de fechas (cada 3 semanas)
    dots = []
    for i, (px, py, date_str, cnt) in enumerate(pts):
        short_date = date_str[5:]  # MM-DD
        if i % 3 == 0 or i == len(pts) - 1:
            dots.append(f'<text x="{px}" y="{y_bot + 22}" text-anchor="middle" fill="#64748B" font-family="Consolas, monospace" font-size="10">{short_date}</text>')
        if cnt > 0:
            dots.append(f'<circle cx="{px}" cy="{py}" r="4" fill="#080C16" stroke="#00D9FF" stroke-width="2"/>')
            if cnt == max_val:
                dots.append(
                    f'<circle cx="{px}" cy="{py}" r="8" fill="none" stroke="#00D9FF" stroke-opacity="0.7" stroke-width="1.4">'
                    f'<animate attributeName="r" values="4;13;4" dur="2.8s" repeatCount="indefinite"/>'
                    f'<animate attributeName="stroke-opacity" values="0.9;0;0.9" dur="2.8s" repeatCount="indefinite"/>'
                    f'</circle>'
                )
        else:
            dots.append(f'<circle cx="{px}" cy="{py}" r="2.2" fill="#334155"/>')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 250" width="1200" height="250" role="img" aria-label="Gráfico de actividad semanal de {login}">
  <defs>
    <linearGradient id="bgAc" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#060A14"/>
      <stop offset="55%" stop-color="#080C16"/>
      <stop offset="100%" stop-color="#0D1117"/>
    </linearGradient>
    <linearGradient id="lineAc" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#0066FF"/>
      <stop offset="50%" stop-color="#00D9FF"/>
      <stop offset="100%" stop-color="#7C3AED"/>
    </linearGradient>
    <linearGradient id="areaAc" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#00D9FF" stop-opacity="0.34"/>
      <stop offset="55%" stop-color="#0066FF" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="#080C16" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="scanAc" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#0066FF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#00D9FF" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="#7C3AED" stop-opacity="0"/>
    </linearGradient>
    <filter id="glowAc" x="-10%" y="-30%" width="120%" height="160%">
      <feGaussianBlur stdDeviation="2.5" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <clipPath id="clipAc">
      <rect x="0" y="0" width="1200" height="250" rx="14"/>
    </clipPath>
  </defs>

  <g clip-path="url(#clipAc)">
    <rect width="1200" height="250" fill="url(#bgAc)"/>
    <rect x="0" y="0" width="1200" height="2.5" fill="url(#lineAc)"/>
    <rect x="-240" y="0" width="240" height="2.5" fill="url(#scanAc)">
      <animate attributeName="x" from="-240" to="1220" dur="5.2s" repeatCount="indefinite"/>
    </rect>

    <!-- Header -->
    <circle cx="30" cy="30" r="3.5" fill="#00D9FF">
      <animate attributeName="opacity" values="1;0.3;1" dur="2.2s" repeatCount="indefinite"/>
    </circle>
    <text x="44" y="34" fill="#00D9FF" font-family="Consolas, 'JetBrains Mono', monospace" font-size="11.5" font-weight="600" letter-spacing="1.6">ACTIVIDAD DE CONTRIBUCIONES // ÚLTIMAS {n} SEMANAS</text>
    <text x="1148" y="34" text-anchor="end" fill="#8B949E" font-family="Consolas, 'JetBrains Mono', monospace" font-size="10.5">TOTAL AÑO: <tspan fill="#F5F7FA" font-weight="700">{m["total_contributions"]}</tspan></text>

    {"".join(grid_lines)}

    <!-- Area & glowing curve -->
    <path d="{area_d}" fill="url(#areaAc)"/>
    <path d="{line_d}" fill="none" stroke="url(#lineAc)" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round" filter="url(#glowAc)"/>

    {"".join(dots)}

    <rect x="0.75" y="0.75" width="1198.5" height="248.5" rx="13.5" fill="none" stroke="#1E293B" stroke-width="1.2"/>
  </g>
</svg>
'''


def update_readme_recent_repos(readme_path: Path, repos: list) -> bool:
    start_marker = "<!-- RECENT-REPOS:START -->"
    end_marker = "<!-- RECENT-REPOS:END -->"
    if not readme_path.exists():
        return False
    content = readme_path.read_text(encoding="utf-8")
    if start_marker not in content or end_marker not in content:
        return False

    if repos:
        rows = [
            "| Proyecto | Descripción | Lenguaje | Actualizado |",
            "| :--- | :--- | :---: | :---: |",
        ]
        for r in repos:
            name = r["name"]
            url = r["url"]
            desc = r["description"].replace("|", "\\|") if r["description"] else "Repositorio público en desarrollo."
            lang = f"`{r['language']}`" if r["language"] != "—" else "—"
            pushed = r["pushed_at"] or "—"
            rows.append(f"| [**{name}**]({url}) | {desc} | {lang} | `{pushed}` |")
        block = "\n".join(rows)
    else:
        block = "_Sin repositorios públicos recientes todavía._"

    before = content.split(start_marker, 1)[0]
    after = content.split(end_marker, 1)[1]
    updated = f"{before}{start_marker}\n{block}\n{end_marker}{after}"
    readme_path.write_text(updated, encoding="utf-8")
    return True


def main() -> int:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("assets/stats")
    out_dir.mkdir(parents=True, exist_ok=True)

    json_file = os.environ.get("STATS_JSON_PATH")
    if json_file:
        raw = json.loads(Path(json_file).read_text(encoding="utf-8-sig"))
    else:
        username = os.environ.get("GITHUB_USERNAME", "MORFEO99")
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            print("ERROR: GITHUB_TOKEN is required when STATS_JSON_PATH is not set.", file=sys.stderr)
            return 1
        raw = fetch_stats(username, token)

    metrics = parse_user_metrics(raw)
    (out_dir / "overview.svg").write_text(render_overview_svg(metrics), encoding="utf-8")
    (out_dir / "languages.svg").write_text(render_languages_svg(metrics), encoding="utf-8")
    (out_dir / "activity.svg").write_text(render_activity_svg(metrics), encoding="utf-8")

    readme_path = Path(os.environ.get("README_PATH", "README.md"))
    if update_readme_recent_repos(readme_path, metrics["recent_repos"]):
        print(f"Updated recent repositories table in {readme_path}")

    print(f"Generated overview.svg, languages.svg, activity.svg in {out_dir}")
    print(json.dumps({k: v for k, v in metrics.items() if k not in ("recent_weeks", "recent_repos")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
