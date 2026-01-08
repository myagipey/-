import streamlit as st
import pandas as pd
import folium
from folium import Element
from streamlit_folium import st_folium
import altair as alt
import json
import os
import time
import textwrap
import numpy as np

# ==============================================================================
# 1. 页面配置
# ==============================================================================
st.set_page_config(
    page_title="文明的回响",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ------------------------------------------------------------------------------
# 2. CSS 样式 (去黑边 + 布局优化)
# ------------------------------------------------------------------------------
THEME_BG = "#F6F3EC"
CARD_BG = "#FFFFFF"
TEXT_COLOR = "#000000"
MULTISELECT_BG = "#F6F3EC"
MULTISELECT_TAG_BG = "#5C382E"

st.markdown(f"""
<style>
    /* 引入宋体用于标题，但正文和悬浮框将使用默认字体 */
    @import url('https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@400;700&display=swap');

    header[data-testid="stHeader"] {{ display: none; }}

    .stApp {{ 
        background-color: {THEME_BG}; 
        /* 全局默认字体设为宋体，但 Tooltip 会在内部强制覆盖为无衬线体 */
        font-family: 'Noto Serif SC', 'SimSun', "Songti SC", serif !important;
        font-weight: 700 !important;
    }}

    h1 {{
        font-family: 'Noto Serif SC', "SimSun", serif !important;
        font-weight: 900 !important;
        color: {TEXT_COLOR} !important;
        font-size: 36px !important;
        margin: 0px 0px 10px 0px !important;
        border-bottom: 4px solid {TEXT_COLOR};
        padding-bottom: 8px !important;
    }}

    div[data-testid="stContainer"] {{
        background-color: {CARD_BG};
        border-radius: 4px;
        border: 0px solid #E5E5E5;
    }}

    div[data-testid="stBorderContainer"] {{
        background-color: {CARD_BG};
        border: 1px solid #ddd;
        padding: 15px !important;
        box-shadow: 0 1px 2px rgba(0,0,0,0.05);
    }}

    /* 修复 iframe 黑边问题，强制设为浅灰细边框 */
    iframe {{
        border: 1px solid #e0e0e0 !important;
        border-radius: 4px !important;
        box-shadow: none !important;
    }}
    div[data-testid="stIFrame"] {{
        border: none !important;
    }}

    div[data-testid="stMetricLabel"] label, div[data-testid="stMetricValue"] div {{ 
        color: #000000 !important; 
        font-family: 'Noto Serif SC', "SimSun", serif !important;
        font-weight: 700 !important;
    }}

    /* Tab 样式 */
    button[data-baseweb="tab"] {{ background-color: transparent !important; }}
    button[data-baseweb="tab"] div {{ font-family: 'Noto Serif SC'; font-size: 20px !important; font-weight: 900 !important; color: #666 !important; }}
    button[data-baseweb="tab"][aria-selected="true"] div {{ color: #8B4513 !important; }}
    div[data-baseweb="tab-highlight"] {{ background-color: #8B4513 !important; height: 4px !important; }}

    div[data-baseweb="select"] > div {{ background-color: {MULTISELECT_BG} !important; border: 1px solid #d0d0d0 !important; }}
    span[data-baseweb="tag"] {{ background-color: {MULTISELECT_TAG_BG} !important; border-color: {MULTISELECT_TAG_BG} !important; }}
    span[data-baseweb="tag"] > span {{ color: #ffffff !important; }}

    /* 隐藏 Select 的 label 文字 (如果 label_visibility="collapsed" 不起作用时的双重保险) */
    .stMultiSelect label {{ display: none !important; }}
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------------------
# 3. 数据处理
# ------------------------------------------------------------------------------
@st.cache_data
def load_data():
    file_path = 'relics_data.json'
    if not os.path.exists(file_path): return None, [], {}, []

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except:
        return None, [], {}, []

    df = pd.DataFrame(data)
    if 'value' not in df.columns: return None, [], {}, []

    df['lng'] = df['value'].apply(lambda x: x[0])
    df['lat'] = df['value'].apply(lambda x: x[1])
    df = df[(df['lng'] > 70) & (df['lng'] < 140) & (df['lat'] > 3) & (df['lat'] < 60)]

    colors = {
        "古遗址": "#BB9149", "古墓葬": "#E4D59C", "古建筑": "#6B8090",
        "石窟寺": "#7D8264", "近现代": "#933837", "其他": "#95A5A6"
    }
    hex_colors = {k: v for k, v in colors.items()}
    all_types = list(colors.keys())

    df['color'] = df['type'].apply(lambda t: next((v for k, v in colors.items() if k in str(t)), colors['其他']))

    def clean_main_type(t):
        if not isinstance(t, str): return "其他"
        if "近现代" in t: return "近现代"
        return t.split('及')[0]

    df['main_type'] = df['type'].apply(clean_main_type)

    period_order = ["旧石器", "新石器", "夏商周", "秦汉", "三国两晋南北朝", "隋唐五代", "宋辽金元", "明清", "近现代"]

    def map_period(p):
        p = str(p)
        if "旧石器" in p: return "旧石器"
        if "新石器" in p: return "新石器"
        if any(x in p for x in ["夏", "商", "周"]): return "夏商周"
        if any(x in p for x in ["秦", "汉"]): return "秦汉"
        if any(x in p for x in ["三国", "晋", "南北朝"]): return "三国两晋南北朝"
        if any(x in p for x in ["隋", "唐", "五代"]): return "隋唐五代"
        if any(x in p for x in ["宋", "辽", "金", "元"]): return "宋辽金元"
        if any(x in p for x in ["明", "清"]): return "明清"
        if any(x in p for x in ["18", "19", "20", "革命", "近现代"]): return "近现代"
        return "其他"

    df['sim_period'] = df['period'].apply(map_period)
    return df, period_order, colors, all_types


data_result = load_data()
if data_result[0] is None:
    st.error("数据文件 relics_data.json 未找到")
    st.stop()

df, period_order, type_colors, all_types = data_result

# ------------------------------------------------------------------------------
# 4. 创建 Tabs
# ------------------------------------------------------------------------------
st.markdown("<h1>文明的回响：国保单位时空演变图谱</h1>", unsafe_allow_html=True)
tab_explore, tab_story = st.tabs(["探索模式", "故事模式"])

# ==============================================================================
# TAB 1: 探索模式
# ==============================================================================
with tab_explore:
    selected_provs = []
    selected_time_periods = []

    if "rank_chart" in st.session_state:
        try:
            sel = st.session_state.rank_chart
            if hasattr(sel, "selection") and len(sel.selection.prov_click) > 0:
                for x in sel.selection.prov_click:
                    if 'province_label' in x: selected_provs.append(x['province_label'].split(' ')[0])
        except:
            pass

    if "time_chart" in st.session_state:
        try:
            sel = st.session_state.time_chart
            if hasattr(sel, "selection"):
                if "time_click" in sel.selection and len(sel.selection.time_click) > 0:
                    for item in sel.selection.time_click:
                        if 'sim_period' in item: selected_time_periods.append(item['sim_period'])
                elif "time_brush" in sel.selection:
                    brush = sel.selection.time_brush
                    if 'sim_period' in brush: selected_time_periods = brush['sim_period']
        except:
            pass

    col_map, col_right = st.columns([3.2, 1], gap="medium")

    with col_map:
        # label_visibility="collapsed" 隐藏 "筛选文物类型" 文字
        selected_types = st.multiselect(
            "筛选文物类型",
            all_types,
            default=all_types,
            key="type_selector",
            label_visibility="collapsed"
        )

        df_base = df[df['main_type'].isin(selected_types)] if selected_types else df
        df_map = df_base.copy()
        if selected_provs: df_map = df_map[df_map['province'].isin(selected_provs)]
        if selected_time_periods: df_map = df_map[df_map['sim_period'].isin(selected_time_periods)]

        df_rank = df_base.copy()
        if selected_time_periods: df_rank = df_rank[df_rank['sim_period'].isin(selected_time_periods)]

        df_time = df_base.copy()
        if selected_provs: df_time = df_time[df_time['province'].isin(selected_provs)]

        # --- 构建 Folium 地图 ---
        m = folium.Map(
            location=[35.0, 105.0],
            zoom_start=4,
            tiles=None,
            control_scale=True,
            prefer_canvas=True
        )

        folium.TileLayer(
            tiles="https://webrd02.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=7&x={x}&y={y}&z={z}",
            attr="高德地图",
            name="高德地图",
            overlay=False,
            control=True
        ).add_to(m)

        display_limit = 3000
        for idx, row in df_map.head(display_limit).iterrows():
            # --- 【重点修正】完全参考图一的悬浮样式 ---
            # 1. font-family: sans-serif (使用默认无衬线字体)
            # 2. 标题颜色 #E65100 (深橙色)
            # 3. 布局紧凑，无宋体痕迹
            tooltip_html = f"""
            <div style="
                font-family: 'Microsoft YaHei', sans-serif !important; 
                padding: 2px;
                min-width: 120px;
            ">
                <div style="
                    color: #E65100; 
                    font-weight: 900; 
                    font-size: 16px; 
                    line-height: 1.4; 
                    margin-bottom: 4px;
                ">{row['name']}</div>
                <div style="
                    color: #444; 
                    font-size: 14px; 
                    line-height: 1.4;
                    margin-bottom: 2px;
                ">{row['province']} {row['city']}</div>
                <div style="
                    color: #777; 
                    font-size: 13px; 
                    line-height: 1.4;
                ">{row['period']} | {row['type']}</div>
            </div>
            """

            folium.CircleMarker(
                location=[row['lat'], row['lng']],
                radius=3.5,  # 稍微调大一点点
                color='white',  # 【修正】边框颜色改为白色
                weight=0.5,  # 【修正】边框极细
                fill=True,
                fill_color=row['color'],
                fill_opacity=0.9,  # 填充更实
                tooltip=tooltip_html
            ).add_to(m)

        # 注入左下角图例
        items_html = ""
        display_types = [t for t in all_types if t in selected_types]
        for name in display_types:
            color = type_colors.get(name, "#95A5A6")
            items_html += f"""<div style="display: flex; align-items: center; margin-bottom: 6px;"><div style="width: 12px; height: 12px; background-color: {color}; margin-right: 8px; border-radius: 2px;"></div><div style="color: #333; font-size: 12px; font-weight: 700;">{name}</div></div>"""

        if items_html:
            legend_html = f"""
            <div style="
                position: fixed; 
                bottom: 20px; left: 20px; 
                z-index: 9999; 
                background-color: rgba(255, 255, 255, 0.9); 
                border: 1px solid #e0e0e0; 
                border-radius: 4px; 
                padding: 12px 15px; 
                width: auto;
                box-shadow: 0 2px 8px rgba(0,0,0,0.15);
                font-family: sans-serif !important; 
            ">
                <div style="font-weight: 700; margin-bottom: 5px; font-size: 13px; color: #2c3e50; border-bottom: 1px solid #eee;">图例</div>
                {items_html}
            </div>
            """
            m.get_root().html.add_child(Element(legend_html))

        st_folium(m, width="100%", height=500, returned_objects=[])

    with col_right:
        with st.container(border=True):
            st.markdown(f"""
            <div style="color:#000000; font-weight:bold; margin-bottom:15px; padding-left:0px; font-family: 'Noto Serif SC', SimSun;">数据概览</div>
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <div style="text-align: center; flex: 1;">
                    <div style="font-size: 24px; font-weight: bold; color: #000000; line-height: 1; font-family: 'Noto Serif SC', SimSun;">{len(df_map)}</div>
                    <div style="font-size: 12px; color: #666; margin-top: 5px; font-family: 'Noto Serif SC', SimSun; font-weight: bold;">当前显示</div>
                </div>
                <div style="width: 1px; height: 30px; background-color: #eee;"></div>
                <div style="text-align: center; flex: 1;">
                    <div style="font-size: 24px; font-weight: bold; color: #000000; line-height: 1; font-family: 'Noto Serif SC', SimSun;">{len(df_map['province'].unique())}</div>
                    <div style="font-size: 12px; color: #666; margin-top: 5px; font-family: 'Noto Serif SC', SimSun; font-weight: bold;">覆盖省份</div>
                </div>
            </div>
            """, unsafe_allow_html=True)

        with st.container(border=True, height=440):
            st.markdown(
                """<div style="color:#000000; font-weight:bold; margin-bottom:10px; font-family: 'Noto Serif SC', SimSun;">各省文物数量排名</div>""",
                unsafe_allow_html=True)
            prov_counts = df_rank['province'].value_counts().reset_index()
            prov_counts.columns = ['province', 'count']
            prov_counts['province_label'] = prov_counts['province'] + "   " + prov_counts['count'].astype(str)
            BAR_COLOR = "#95A5A6"
            click = alt.selection_point(fields=['province_label'], name="prov_click", toggle=True)
            chart_height = len(prov_counts) * 25
            base = alt.Chart(prov_counts).encode(y=alt.Y('province_label', sort='-x', title=None,
                                                         axis=alt.Axis(labelColor="black", labelFontSize=13,
                                                                       ticks=False, domain=False,
                                                                       labelFont="Noto Serif SC",
                                                                       labelFontWeight="normal")))

            bars = base.mark_bar(cornerRadiusEnd=3, height=18).encode(
                x=alt.X('count', axis=None),
                color=alt.condition(click, alt.value(BAR_COLOR), alt.value("#BDC3C7")),
                tooltip=[alt.Tooltip('province', title='省份'), alt.Tooltip('count', title='数量')]
            )

            chart_rank = bars.add_params(click).properties(background='transparent', height=chart_height)
            st.altair_chart(chart_rank, use_container_width=True, on_select="rerun", key="rank_chart")

    with st.container(border=True):
        st.markdown(
            """<div style="color:#000000; font-weight:bold; padding-left:0px; margin-bottom:5px; font-family: 'Noto Serif SC', SimSun;">历史朝代演变</div>""",
            unsafe_allow_html=True)
        brush = alt.selection_interval(encodings=['x'], name="time_brush")
        click_time = alt.selection_point(fields=['sim_period'], name="time_click")
        time_df_agg = df_time.groupby(['sim_period', 'main_type']).size().reset_index(name='count')
        time_df_agg['color'] = time_df_agg['main_type'].map(type_colors)

        chart_line = alt.Chart(time_df_agg).mark_bar().encode(
            x=alt.X('sim_period', sort=period_order, title=None,
                    axis=alt.Axis(labelColor="black", labelAngle=0, grid=False, domainColor="#DDD",
                                  labelFont="Noto Serif SC", labelFontWeight="normal")),
            y=alt.Y('count', title="文化遗产数量",
                    axis=alt.Axis(titleColor="black", labelColor="black", grid=True, gridColor="#EEE", gridDash=[2, 2],
                                  titleFont="Noto Serif SC", labelFont="Noto Serif SC", labelFontWeight="normal",
                                  titleFontWeight="bold")),
            color=alt.Color('color', scale=None, legend=None),
            opacity=alt.condition(brush | click_time, alt.value(1), alt.value(0.3)),
            tooltip=[alt.Tooltip('main_type', title='类型'), alt.Tooltip('count', title='数量')]
        ).add_params(brush, click_time).properties(height=200, background='transparent').configure_view(strokeWidth=0)
        st.altair_chart(chart_line, use_container_width=True, on_select="rerun", key="time_chart")

# ==============================================================================
# TAB 2: 故事模式 (Tooltip 和点样式同步更新)
# ==============================================================================
# ==============================================================================
# TAB 2: 故事模式 (终极版：河流分流效果 + 动态支线)
# ==============================================================================
with tab_story:
    c_left, c_right = st.columns([1.2, 2.8], gap="large")

    STORY_ROUTES = {
        "🗿 丝绸之路": {
            "points": [[108.9, 34.2], [105.7, 35.5], [103.8, 36.0], [100.2, 38.9], [98.5, 39.7], [94.6, 40.1],
                       [89.1, 42.9], [82.9, 41.7], [75.9, 39.4]],
            "branches": [
                [[94.6, 40.1], [88.0, 39.0], [80.0, 37.1], [75.9, 39.4]],  # 南道 (从敦煌分出)
                [[89.1, 42.9], [87.6, 43.8], [81.3, 43.9]]  # 北道 (从吐鲁番分出)
            ],
            "color": "#B8860B", "filter": ["石窟寺", "古遗址", "古墓葬"], "view": [38.0, 96.0], "zoom": 5,
            "desc": ["🚩 起点：长安（西安）", "🐪 天水/兰州", "🏔️ 河西走廊", "🎨 敦煌莫高窟", "🔥 吐鲁番", "🎶 龟兹",
                     "🏁 终点：疏勒"]
        },
        "🚩 红色长征": {
            "points": [[116.0, 25.8], [111.0, 25.5], [106.9, 27.7], [104.0, 26.5], [102.2, 29.9], [102.5, 31.0],
                       [103.0, 32.0], [104.5, 33.5], [107.5, 35.5], [109.4, 36.6]],
            "branches": [
                [[102.5, 31.0], [100.0, 31.5], [98.0, 32.0], [103.0, 32.0]]  # 西路军 (从四川分出)
            ],
            "color": "#B22222", "filter": ["近现代"], "view": [32.0, 108.0], "zoom": 5,
            "desc": ["🚩 起点：江西瑞金", "⚔️ 血战湘江", "💡 遵义会议", "🌊 巧渡金沙江", "🌉 飞夺泸定桥", "🏔️ 爬雪山过草地",
                     "🤝 吴起镇会师", "🏁 终点：延安"]
        },
        "🌊 京杭大运河": {
            "points": [[120.1, 30.2], [120.6, 31.3], [119.9, 31.8], [119.4, 32.4], [119.0, 33.5], [117.5, 34.8],
                       [116.5, 35.4], [116.0, 37.0], [117.2, 39.1], [116.4, 39.9]],
            "branches": [
                [[120.1, 30.2], [121.5, 29.9]],  # 浙东运河 (从杭州分出)
                [[119.0, 33.5], [114.5, 34.5], [113.6, 34.7]]  # 通济渠 (从淮安附近分出)
            ],
            "color": "#006464", "filter": ["古建筑", "古遗址"], "view": [35.0, 118.0], "zoom": 6,
            "desc": ["🚩 南端：杭州", "🛶 苏州/无锡", "🌉 扬州", "🌾 淮安", "⛰️ 济宁", "⚓ 天津", "🏁 北端：北京"]
        },
        "🍵 茶马古道": {
            "points": [[100.2, 25.6], [99.7, 27.8], [98.6, 29.6], [97.1, 31.1], [91.1, 29.6]],
            "branches": [
                [[98.6, 29.6], [102.0, 30.0], [104.0, 30.6]],  # 川藏线 (逆向汇入，视觉上像分流)
                [[91.1, 29.6], [88.8, 29.2], [85.0, 28.0]]  # 南亚线 (从拉萨延伸)
            ],
            "color": "#8B4513", "filter": ["古建筑", "古遗址"], "view": [28.0, 98.0], "zoom": 6,
            "desc": ["🚩 起点：云南大理", "🏰 丽江古城", "🏔️ 香格里拉", "🌊 澜沧江峡谷", "❄️ 昌都", "🏁 终点：拉萨"]
        },
        "🌊 海上丝绸之路": {
            "points": [[118.6, 24.8], [113.2, 23.1], [110.3, 20.0], [109.1, 21.4], [105.0, 15.0]],
            "branches": [
                [[113.2, 23.1], [115.0, 20.0], [118.0, 15.0]]  # 下南洋东线 (从广州分出)
            ],
            "color": "#00008B", "filter": ["古遗址", "古墓葬"], "view": [22.0, 112.0], "zoom": 5,
            "desc": ["🚩 起点：泉州", "🚢 广州", "🥥 海口", "🌊 合浦", "🏁 驶向深蓝"]
        }
    }


    def get_bezier_path(control_points, steps=30):  # 增加平滑度
        points = np.array(control_points)
        path = []
        for i in range(len(points) - 1):
            p0, p1 = points[i], points[i + 1]
            for j in range(steps):
                t = j / steps
                path.append([(p0[0] + (p1[0] - p0[0]) * t), (p0[1] + (p1[1] - p0[1]) * t)])
        path.append(points[-1].tolist())
        return path


    with c_left:
        st.markdown("""
        <div style="margin-bottom: 20px;">
            <h3 style="font-family: 'Noto Serif SC', SimSun; font-weight: 900; margin: 0; color: #000;">📜 历史脉络与文明叙事</h3>
            <p style="font-family: 'Noto Serif SC', SimSun; font-weight: bold; color: #666; font-size: 14px; margin-top: 5px;">
                请拖动下方滑块，手动查看文明传播路径。<br>
                <span style="font-size:12px; color:#999;">(支线将随主线进度动态分流)</span>
            </p>
        </div>
        """, unsafe_allow_html=True)

        selected_story = st.radio("请选择历史脉络", list(STORY_ROUTES.keys()), label_visibility="collapsed")
        story_data = STORY_ROUTES[selected_story]
        st.markdown("---")

        # ----------------------------------------------------------------------
        # 1. 核心计算：一次性计算主线、支线、以及它们的连接点
        # ----------------------------------------------------------------------
        if "cached_story_data" not in st.session_state or st.session_state.get("last_story_key") != selected_story:
            # A. 生成主线平滑路径
            full_main_path = get_bezier_path(story_data["points"])
            main_path_np = np.array(full_main_path)

            # B. 处理支线 & 计算触发点
            processed_branches = []
            if "branches" in story_data:
                for b_points in story_data["branches"]:
                    # 平滑支线
                    smooth_branch = get_bezier_path(b_points)
                    branch_start = np.array(smooth_branch[0])

                    # 寻找支线起点在主线上的最近索引 (Trigger Index)
                    dists = np.linalg.norm(main_path_np - branch_start, axis=1)
                    trigger_idx = np.argmin(dists)

                    processed_branches.append({
                        "path": smooth_branch,
                        "trigger_idx": trigger_idx  # 只有主线走到这里，支线才开始画
                    })

            # C. 预计算背景点 (保持之前的优化)
            bg_df = df[df['main_type'].isin(story_data['filter'])].copy()
            # ... (保持原有的空间过滤逻辑) ...
            min_lng, max_lng = main_path_np[:, 0].min() - 3, main_path_np[:, 0].max() + 3
            min_lat, max_lat = main_path_np[:, 1].min() - 3, main_path_np[:, 1].max() + 3
            bg_df = bg_df[(bg_df['lng'] >= min_lng) & (bg_df['lng'] <= max_lng) & (bg_df['lat'] >= min_lat) & (
                        bg_df['lat'] <= max_lat)]

            if not bg_df.empty:
                artifact_coords = bg_df[['lng', 'lat']].to_numpy()
                dists_matrix = np.linalg.norm(artifact_coords[:, np.newaxis, :] - main_path_np[np.newaxis, :, :],
                                              axis=2)
                bg_df['activation_step'] = np.argmin(dists_matrix, axis=1)
                bg_df['min_dist'] = np.min(dists_matrix, axis=1)
                bg_df = bg_df[bg_df['min_dist'] < 2.0]

            # 存入 Session
            st.session_state["cached_story_data"] = {
                "main_path": full_main_path,
                "branches": processed_branches,
                "bg_df": bg_df
            }
            st.session_state["last_story_key"] = selected_story

        # 取出缓存数据
        cache = st.session_state["cached_story_data"]
        full_path = cache["main_path"]
        branches_info = cache["branches"]
        bg_df = cache["bg_df"]

        # 2. 滑块控制
        progress = st.slider("🕰️ 拖动滑块查看演变", 0, 100, 0)

        # 当前主线进度索引
        current_step_idx = int((progress / 100) * (len(full_path) - 1))
        current_path = full_path[:current_step_idx + 1]

        desc_idx = int((progress / 100) * (len(story_data["desc"]) - 1))
        current_desc = story_data["desc"][desc_idx] if story_data["desc"] else ""

        st.markdown(f"""
        <div style='padding:12px; background:#FDFBF7; border-left:4px solid #8B4513; margin-top:10px; border-radius:4px; font-weight:900; color:#5C382E; font-family: "Noto Serif SC", SimSun;'>
            当前阶段：{current_desc}
        </div>
        """, unsafe_allow_html=True)

    with c_right:
        # 3. 筛选可见点
        if not bg_df.empty:
            visible_df = bg_df[bg_df['activation_step'] <= current_step_idx]
        else:
            visible_df = pd.DataFrame()

        m_story = folium.Map(
            location=story_data["view"],
            zoom_start=story_data["zoom"],
            tiles=None,
            control_scale=True,
            zoom_control=False,
            prefer_canvas=True
        )

        folium.TileLayer(
            tiles="https://webrd02.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=7&x={x}&y={y}&z={z}",
            attr="高德地图", name="高德地图", overlay=False, control=True
        ).add_to(m_story)

        # --------------------------------------------------
        # A. 绘制动态主线
        # --------------------------------------------------
        if len(current_path) > 1:
            folium_path = [[p[1], p[0]] for p in current_path]
            folium.PolyLine(folium_path, color=story_data["color"], weight=5, opacity=0.9).add_to(m_story)
            # 主线头部的点
            head = current_path[-1]
            folium.CircleMarker(location=[head[1], head[0]], radius=6, color="white", fill=True,
                                fill_color=story_data["color"], fill_opacity=1).add_to(m_story)

        # --------------------------------------------------
        # B. 绘制动态支线 (核心逻辑：河流分流)
        # --------------------------------------------------
        for b_info in branches_info:
            trigger = b_info["trigger_idx"]
            b_path = b_info["path"]

            # 如果主线进度超过了触发点 (分叉口)
            if current_step_idx > trigger:
                # 计算支线应该显示多长
                # 逻辑：主线每走一步，支线也走一步 (也可以 * 1.5 加速)
                branch_grow_len = current_step_idx - trigger

                # 截取支线当前应该显示的长度
                current_b_path = b_path[:branch_grow_len + 1]

                if len(current_b_path) > 1:
                    folium_b_path = [[p[1], p[0]] for p in current_b_path]

                    # 样式：和主线完全一样 (实线、同色、同粗)
                    folium.PolyLine(
                        folium_b_path,
                        color=story_data["color"],
                        weight=5,  # 和主线一样粗
                        opacity=0.9  # 和主线一样实
                    ).add_to(m_story)

                    # 给支线头部也加个小点，看起来像水流
                    b_head = current_b_path[-1]
                    folium.CircleMarker(
                        location=[b_head[1], b_head[0]],
                        radius=4,  # 稍微小一点
                        color="white",
                        fill=True,
                        fill_color=story_data["color"],
                        fill_opacity=1
                    ).add_to(m_story)

        # --------------------------------------------------
        # C. 绘制文物点
        # --------------------------------------------------
        for _, row in visible_df.iterrows():
            tooltip_html = f"""
            <div style="font-family: 'Microsoft YaHei', sans-serif !important; padding: 2px; min-width: 120px;">
                <div style="color: {story_data['color']}; font-weight: 900; font-size: 16px; line-height: 1.4; margin-bottom: 4px;">{row['name']}</div>
                <div style="color: #444; font-size: 14px; line-height: 1.4; margin-bottom: 2px;">{row['province']} {row['city']}</div>
                <div style="color: #777; font-size: 13px; line-height: 1.4;">{row['period']} | {row['type']}</div>
            </div>
            """
            folium.CircleMarker(
                location=[row['lat'], row['lng']], radius=3.5, color='white', weight=0.5,
                fill=True, fill_color=story_data["color"], fill_opacity=0.9, tooltip=tooltip_html
            ).add_to(m_story)

        st_folium(m_story, width="100%", height=500, returned_objects=[], key="story_map_static")