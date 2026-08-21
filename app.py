import random
from opencc import OpenCC
import requests
import streamlit as st
import streamlit.components.v1 as components

# 初始化簡轉繁轉換器
cc = OpenCC("s2twp")


def to_tw(text):
    if not text:
        return text
    return cc.convert(text)


# 1. 頁面基本設定
st.set_page_config(
    page_title="今天看哪部？｜電影品味指南",
    layout="wide",
    initial_sidebar_state="collapsed",
)

query_params = st.query_params
if "start" in query_params and query_params["start"] == "true":
    st.session_state.start_app = True

TMDB_API_KEY = "8265bd1679663a7ea12ac168da84d2e8"
BASE_IMAGE_URL = "https://image.tmdb.org/t/p/w500"


# 2. 抓取熱門電影海報 (背景用)
@st.cache_data(ttl=3600)
def get_popular_posters():
    url = f"https://api.themoviedb.org/3/movie/popular?api_key={TMDB_API_KEY}&language=zh-TW&page=1"
    res = requests.get(url).json().get("results", [])
    posters = [
        f"{BASE_IMAGE_URL}{m['poster_path']}"
        for m in res
        if m.get("poster_path")
    ]
    return posters if len(posters) >= 15 else []


# 3. 搜尋電影
def search_movie(query):
    url = f"https://api.themoviedb.org/3/search/movie?api_key={TMDB_API_KEY}&query={query}&language=zh-TW"
    response = requests.get(url).json()
    return response.get("results", [])


# 4. 取得電影詳細資訊
def get_movie_details(movie_id, source_movie=None):
    detail_url = f"https://api.themoviedb.org/3/movie/{movie_id}?api_key={TMDB_API_KEY}&append_to_response=credits,watch/providers,videos&language=zh-TW"
    data = requests.get(detail_url).json()

    poster_path = data.get("poster_path")
    poster_url = (
        f"{BASE_IMAGE_URL}{poster_path}"
        if poster_path
        else "https://via.placeholder.com/500x750?text=No+Poster"
    )

    crew = data.get("credits", {}).get("crew", [])
    director = next(
        (member["name"] for member in crew if member["job"] == "Director"),
        "未知導演",
    )

    cast = data.get("credits", {}).get("cast", [])
    actors = ", ".join([actor["name"] for actor in cast[:3]]) or "未知演員"

    genres_list = [g["name"] for g in data.get("genres", [])]
    genres_str = ", ".join(genres_list) or "未分類"
    runtime = (
        f"{data.get('runtime')} 分鐘" if data.get("runtime") else "未知片長"
    )

    # 串流平台 (TW)
    tw_providers_data = (
        data.get("watch/providers", {})
        .get("results", {})
        .get("TW", {})
        .get("flatrate", [])
    )
    provider_icons = []
    provider_names = []
    for p in tw_providers_data:
        provider_names.append(p.get("provider_name"))
        if p.get("logo_path"):
            provider_icons.append(
                f"https://image.tmdb.org/t/p/w92{p['logo_path']}"
            )

    providers_str = (
        ", ".join(provider_names)
        if provider_names
        else "暫無串流上架資訊（或僅限付費租購買）"
    )

    # 預告片 YouTube Key
    videos = data.get("videos", {}).get("results", [])
    trailer_key = None
    for v in videos:
        if v.get("site") == "YouTube" and v.get("type") in [
            "Trailer",
            "Teaser",
        ]:
            trailer_key = v.get("key")
            break
    if not trailer_key and videos:
        trailer_key = videos[0].get("key")

    match_reason = "風格強烈推薦"
    match_score = int(data.get("vote_average", 7.0) * 10)

    if source_movie:
        if (
            source_movie.get("director") != "未知導演"
            and source_movie.get("director") == director
        ):
            match_reason = "同位導演作品"
            match_score = random.randint(93, 98)
        else:
            src_genres = set(source_movie.get("genres", "").split(", "))
            cur_genres = set(genres_list)
            common = src_genres.intersection(cur_genres)
            if common:
                match_reason = f"同類型：{list(common)[0]}"
                match_score = random.randint(85, 95)
            else:
                match_score = random.randint(78, 88)

    return {
        "id": movie_id,
        "title": to_tw(data.get("title", "未命名電影")),
        "original_title": data.get("original_title", "暫無原名"),
        "poster": poster_url,
        "director": to_tw(director),
        "actors": to_tw(actors),
        "genres": to_tw(genres_str),
        "runtime": runtime,
        "providers": to_tw(providers_str),
        "provider_icons": provider_icons,
        "overview": to_tw(data.get("overview", "暫無簡介")),
        "vote_average": round(data.get("vote_average", 0), 1),
        "trailer_key": trailer_key,
        "match_reason": to_tw(match_reason),
        "match_score": match_score,
    }


# 5. 取得相似推薦
def get_recommendations(movie_id, source_movie):
    rec_url = f"https://api.themoviedb.org/3/movie/{movie_id}/recommendations?api_key={TMDB_API_KEY}&language=zh-TW"
    results = requests.get(rec_url).json().get("results", [])

    if not results:
        return []

    random.shuffle(results)
    selected_items = results[:3]

    recs = []
    for item in selected_items:
        recs.append(get_movie_details(item["id"], source_movie=source_movie))
    return recs


# 根據分類盲盒隨機抽片
def get_random_movie_by_genre(genre_id=None):
    random_page = random.randint(1, 5)
    if genre_id:
        url = f"https://api.themoviedb.org/3/discover/movie?api_key={TMDB_API_KEY}&with_genres={genre_id}&language=zh-TW&page={random_page}"
    else:
        url = f"https://api.themoviedb.org/3/movie/popular?api_key={TMDB_API_KEY}&language=zh-TW&page={random_page}"

    results = requests.get(url).json().get("results", [])
    if results:
        selected = random.choice(results)
        return get_movie_details(selected["id"])
    return None


# ---------------------------------------------------------
# 6. 彈窗 (Dialogs)
# ---------------------------------------------------------
@st.dialog("WARNING")
def show_warning_dialog():
    st.markdown(
        """
        <div style="text-align: center;">
            <div style="font-size: 1.4rem; font-weight: 900; color: #E53E3E; margin: 10px 0 20px 0;">⚠️ 不要再選擇障礙了！快選一部！</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("知道了，馬上選！", use_container_width=True, type="primary"):
        st.session_state.refresh_count = 0
        st.rerun()


@st.dialog("🎉 太棒了！", width="small")
def show_selection_success_dialog(title):
    st.markdown(
        f"""
        <div style="text-align: center; padding: 10px 0;">
            <div style="font-size: 2.5rem; margin-bottom: 10px;">🍿</div>
            <div style="font-size: 1.3rem; font-weight: bold; color: #F4EEDD; margin-bottom: 10px;">就決定是《{title}》了！</div>
            <p style="color: #94A3B8; font-size: 0.95rem;">拿好爆米花，準備享受精彩的電影時光吧！</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


@st.dialog("FILM DETAILS", width="large")
def show_movie_detail_modal(rec):
    st.markdown(
        f'<div class="dialog-title-white">🎬 {rec["title"]}</div>',
        unsafe_allow_html=True,
    )
    if rec["original_title"] and rec["original_title"] != rec["title"]:
        st.markdown(
            f"<p style='color: #94A3B8 !important; font-size: 0.95rem; margin-bottom: 15px;'>ORIGINAL TITLE: {rec['original_title']}</p>",
            unsafe_allow_html=True,
        )

    c1, c2 = st.columns([1, 1.8])

    with c1:
        st.image(rec["poster"], use_container_width=True)

    with c2:
        st.markdown(
            f"<p style='color: #E2E8F0 !important;'><b>⭐ TMDb 評分：</b> {rec['vote_average']} / 10</p>",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"<p style='color: #E2E8F0 !important;'><b>⏱️ 片長：</b> {rec['runtime']}</p>",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"<p style='color: #E2E8F0 !important;'><b>🎬 導演：</b> {rec['director']}</p>",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"<p style='color: #E2E8F0 !important;'><b>👥 主要演員：</b> {rec['actors']}</p>",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"<p style='color: #E2E8F0 !important;'><b>🏷️ 類型：</b> {rec['genres']}</p>",
            unsafe_allow_html=True,
        )

        if rec["provider_icons"]:
            icons_html = "".join(
                [
                    f'<img src="{url}" style="width:22px; height:22px; border-radius:3px; vertical-align:middle; margin-left:6px;">'
                    for url in rec["provider_icons"]
                ]
            )
            st.markdown(
                f"<p style='color: #E2E8F0 !important; display: flex; align-items: center;'><b>📺 台灣串流：</b><span style='margin-left:5px;'>{rec['providers']}</span>{icons_html}</p>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"<p style='color: #E2E8F0 !important;'><b>📺 台灣串流：</b> {rec['providers']}</p>",
                unsafe_allow_html=True,
            )

        st.markdown(
            "<p style='color: #E2E8F0 !important; font-weight: bold; margin-top: 15px; margin-bottom: 5px;'>📝 劇情簡介：</p>",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"<p style='color: #CBD5E1 !important; line-height: 1.6; font-size: 0.95rem;'>{rec['overview']}</p>",
            unsafe_allow_html=True,
        )

    st.divider()

    if rec["trailer_key"]:
        st.markdown(
            "<p style='color: #F4EEDD !important; font-size: 1.1rem; font-weight: bold;'>🎞️ 官方預告片：</p>",
            unsafe_allow_html=True,
        )
        trailer_url = (
            f"https://www.youtube.com/embed/{rec['trailer_key']}?rel=0"
        )
        st.components.v1.iframe(trailer_url, height=360)


# ---------------------------------------------------------
# 7. CSS 全域注入
# ---------------------------------------------------------
st.html("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Anton&family=Bebas+Neue&family=Noto+Sans+TC:wght@400;700;900&display=swap');

.stApp {
    background-color: #0E1117 !important;
    color: #F4EEDD !important;
    font-family: 'Noto Sans TC', sans-serif !important;
}

html { scroll-behavior: smooth !important; }

header[data-testid="stHeader"] {
    background-color: #080A0D !important;
    border-bottom: 1px solid #232832 !important;
}

.cinema-title {
    font-family: 'Anton', 'Bebas Neue', 'Noto Sans TC', sans-serif;
    font-size: 4.5rem; font-weight: 700; letter-spacing: 6px;
    color: #F4EEDD; line-height: 1.1; margin-bottom: 10px;
}

.cinema-subtitle {
    font-family: 'Bebas Neue', 'Noto Sans TC', sans-serif;
    font-size: 1.5rem; letter-spacing: 3px; color: #C0262D;
    text-transform: uppercase; margin-bottom: 25px;
}

.marquee-container {
    width: 100%; overflow: hidden; white-space: nowrap;
    background-color: #F4EEDD; color: #0E1117; padding: 10px 0;
    font-family: 'Bebas Neue', sans-serif; font-size: 1.5rem;
    letter-spacing: 3px; margin-bottom: 30px;
    border-top: 2px solid #000; border-bottom: 2px solid #000;
}

.marquee-content {
    display: inline-block; animation: marquee 20s linear infinite;
}

@keyframes marquee {
    0% { transform: translateX(0%); }
    100% { transform: translateX(-50%); }
}

.custom-ticket-btn {
    display: inline-flex; align-items: center; justify-content: center;
    padding: 16px 45px; font-family: 'Bebas Neue', sans-serif;
    font-size: 1.8rem; letter-spacing: 4px; color: #0E1117 !important;
    background-color: #F4EEDD; border: 2px dashed #0E1117;
    border-radius: 4px; text-decoration: none !important;
    box-shadow: 6px 6px 0px #C0262D; transition: all 0.2s ease;
}

.custom-ticket-btn:hover {
    background-color: #C0262D; color: #F4EEDD !important;
    border-color: #F4EEDD; box-shadow: 8px 8px 0px #F4EEDD;
}

div[data-testid="stWidgetLabel"] label, p {
    color: #E2E8F0 !important; font-weight: 500 !important;
}

.recommend-header-title {
    font-family: 'Anton', 'Bebas Neue', sans-serif;
    font-size: 3.2rem; letter-spacing: 8px; color: #F4EEDD;
    text-align: center; margin-top: 20px; margin-bottom: 25px;
    text-transform: uppercase;
}

.poster-card-wrapper {
    position: relative;
    width: 100%;
}

.poster-container {
    position: relative;
    width: 100%;
    margin-bottom: 10px;
}

.poster-wrapper {
    position: relative;
    width: 100%;
    overflow: hidden;
    border-radius: 8px;
    border: 2px solid transparent;
    transition: all 0.3s cubic-bezier(0.25, 0.8, 0.25, 1);
}

.poster-wrapper img {
    width: 100%;
    border-radius: 6px;
    display: block;
    transition: transform 0.3s ease, filter 0.3s ease;
}

.poster-wrapper:hover {
    border-color: #FFD700 !important;
    box-shadow: 0px 8px 24px rgba(255, 215, 0, 0.4) !important;
}

.poster-wrapper:hover img {
    transform: scale(1.03) !important;
    filter: brightness(1.1) contrast(1.05) !important;
}

/* 右上角契合度標籤 */
.badge-score {
    position: absolute; top: 10px; right: 10px;
    background: rgba(192, 38, 45, 0.92); color: #FFFFFF;
    font-family: 'Bebas Neue', 'Noto Sans TC', sans-serif;
    font-size: 0.95rem; padding: 4px 10px; border-radius: 4px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.5); font-weight: bold;
    letter-spacing: 1px; z-index: 2; pointer-events: none;
}

/* 🎯 專屬「就這部了！」按鈕外框容器：疊加在海報左上角 */
.badge-btn-overlay {
    position: absolute !important;
    top: 10px !important;
    left: 10px !important;
    z-index: 99 !important;
}

/* 強制穿透 Streamlit 結構，100% 改造按鈕外觀 */
.badge-btn-overlay div[data-testid="stButton"] button {
    background-color: #D9822B !important; /* 暖琥珀橘黃 */
    border: 3px solid #8C2200 !important;  /* 經典深紅棕邊框 */
    border-radius: 8px !important;          /* 圓角 */
    padding: 6px 14px !important;
    box-shadow: 0 4px 8px rgba(0, 0, 0, 0.5) !important;
    transition: all 0.2s ease-in-out !important;
}

.badge-btn-overlay div[data-testid="stButton"] button p {
    color: #111111 !important;              /* 粗黑文字 */
    font-family: 'Noto Sans TC', sans-serif !important;
    font-size: 1rem !important;
    font-weight: 900 !important;
    letter-spacing: 0.5px !important;
    margin: 0 !important;
}

/* 🖱️ 滑鼠懸停 (Hover) 效果：變高亮黃色 + 放大與發光 */
.badge-btn-overlay div[data-testid="stButton"] button:hover {
    background-color: #FFC107 !important; /* 超醒目鮮黃色 */
    border-color: #CC0000 !important;     /* 邊框變亮紅 */
    transform: scale(1.12) !important;     /* 明顯放大 */
    box-shadow: 0 0 15px rgba(255, 193, 7, 0.8) !important; /* 黃光醒目發光 */
}

.badge-btn-overlay div[data-testid="stButton"] button:hover p {
    color: #000000 !important;
}

.card-title-box {
    font-family: 'Anton', 'Noto Sans TC', sans-serif;
    height: 3rem; display: -webkit-box; -webkit-line-clamp: 2;
    -webkit-box-orient: vertical; overflow: hidden;
    margin-top: 8px; margin-bottom: 4px;
}

.card-title-box h4 { font-size: 1.35rem !important; color: #F4EEDD !important; margin: 0 !important; }

.card-tag-box {
    display: inline-block; background-color: #232832; color: #E2E8F0;
    font-size: 0.85rem; padding: 2px 8px; border-radius: 3px;
    border-left: 3px solid #C0262D; margin-bottom: 8px;
}

.provider-icons-row { display: flex; gap: 6px; align-items: center; margin-bottom: 12px; height: 30px; }
.provider-icon { width: 26px; height: 26px; border-radius: 4px; object-fit: cover; }

button[kind="primary"] {
    background-color: #C0262D !important; border: none !important;
    border-radius: 2px !important; padding: 12px 24px !important;
    box-shadow: 4px 4px 0px #000 !important; transition: all 0.2s ease !important;
}

button[kind="primary"]:hover {
    background-color: #E62B34 !important; box-shadow: 2px 2px 0px #000 !important;
}

button[kind="primary"] * {
    font-family: 'Bebas Neue', 'Noto Sans TC', sans-serif !important;
    font-size: 1.3rem !important; letter-spacing: 2px !important; color: #FFFFFF !important;
}

button[kind="secondary"] { background-color: #F4EEDD !important; border: 1px solid #0E1117 !important; }
button[kind="secondary"] * { color: #0E1117 !important; font-weight: 700 !important; }

div[role="dialog"], div[data-testid="stDialog"] > div {
    background-color: #1F242D !important; color: #E2E8F0 !important;
    border: 1px solid #333947 !important;
}

div[data-testid="stDialog"] header { display: none !important; }

.dialog-title-white {
    color: #FFFFFF !important;
    font-size: 2rem !important;
    font-weight: bold !important;
    text-align: left !important;
    margin-bottom: 5px !important;
    line-height: 1.3 !important;
}

.poster-bg-container {
    position: fixed; top: 0; left: 0; width: 100vw; height: 100vh;
    z-index: 0; overflow: hidden; display: flex; justify-content: space-around;
    filter: blur(4px) grayscale(40%); opacity: 0.25; pointer-events: none;
}

.poster-col { width: 28%; overflow: hidden; }
.poster-track { display: flex; flex-direction: column; gap: 20px; }
.scroll-up .poster-track { animation: infiniteScrollUp 45s linear infinite; }
.scroll-down .poster-track { animation: infiniteScrollDown 50s linear infinite; }

@keyframes infiniteScrollUp { 0% { transform: translateY(0); } 100% { transform: translateY(-50%); } }
@keyframes infiniteScrollDown { 0% { transform: translateY(-50%); } 100% { transform: translateY(0); } }

.poster-img { width: 100%; border-radius: 4px; object-fit: cover; }
.main .block-container { position: relative; z-index: 1; }

@keyframes filmSlide {
    from { opacity: 0; transform: translateY(20px); }
    to { opacity: 1; transform: translateY(0); }
}

.film-appear { animation: filmSlide 0.5s ease-out forwards; }
</style>
""")


# ---------------------------------------------------------
# 8. UI 流程與 Session State 管理
# ---------------------------------------------------------
if "start_app" not in st.session_state:
    st.session_state.start_app = False

if "do_search" not in st.session_state:
    st.session_state.do_search = False

if "show_recommend_section" not in st.session_state:
    st.session_state.show_recommend_section = False

if "current_recommendations" not in st.session_state:
    st.session_state.current_recommendations = []

if "selected_movie_info" not in st.session_state:
    st.session_state.selected_movie_info = None

if "refresh_count" not in st.session_state:
    st.session_state.refresh_count = 0


def render_background_posters():
    all_posters = get_popular_posters()
    if len(all_posters) >= 15:
        col1_list = all_posters[0:5]
        col2_list = all_posters[5:10]
        col3_list = all_posters[10:15]

        def build_track_html(img_list):
            double_list = img_list + img_list
            imgs_html = "".join(
                [f'<img src="{img}" class="poster-img">' for img in double_list]
            )
            return f'<div class="poster-track">{imgs_html}</div>'

        bg_html = f"""
        <div class="poster-bg-container">
            <div class="poster-col scroll-up">{build_track_html(col1_list)}</div>
            <div class="poster-col scroll-down">{build_track_html(col2_list)}</div>
            <div class="poster-col scroll-up">{build_track_html(col3_list)}</div>
        </div>
        """
        st.markdown(bg_html, unsafe_allow_html=True)


# === 階段 1：網站入口 ===
if not st.session_state.start_app:
    render_background_posters()

    marquee_text = " ✴ JUST PICK ONE. ✴ JUST PICK ONE. ✴ JUST PICK ONE. ✴ JUST PICK ONE. " * 5
    st.markdown(
        f"""
        <div class="marquee-container">
            <div class="marquee-content">{marquee_text}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(
        """
        <div style="text-align: center;">
            <div class="cinema-title">今天看哪部？</div>
            <div class="cinema-subtitle">🍿 終結你的電影選擇障礙 🎬</div>
            <br><br>
            <div style="display: flex; justify-content: center;">
                <a href="?start=true" target="_self" class="custom-ticket-btn">🎟️ LET'S GO →</a>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# === 階段 2：搜尋頁面 ===
else:
    st.markdown(
        """
        <div style="text-align: center;">
            <h1 class="cinema-title" style="font-size: 3.8rem;">今天看哪部？</h1>
            <p class="cinema-subtitle" style="color: #F4EEDD; letter-spacing: 1px;">輸入一部你喜歡的電影，我們會推薦相似的電影給你！</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _, search_center_col, _ = st.columns([1, 2, 1])
    with search_center_col:
        st.markdown("### 🔍 SEARCH FILM")
        search_input = st.text_input(
            "請輸入電影名稱：",
            value="",
            placeholder="例如：Inception, Oppenheimer...",
        )

        if st.button("SEARCH NOW 🎬", use_container_width=True, type="primary"):
            if search_input.strip():
                st.session_state.do_search = True
                st.session_state.show_recommend_section = False
                st.session_state.current_recommendations = []
                st.session_state.selected_movie_info = None
                st.session_state.refresh_count = 0
            else:
                st.warning("請先輸入電影名稱！")

        st.write("")
        st.html("""
        <style>
        button[key="btn_no_idea_custom"] {
            background-color: #000000 !important;
            border: 1px solid #333947 !important;
        }
        button[key="btn_no_idea_custom"]:hover {
            background-color: #161B22 !important;
            border-color: #C0262D !important;
        }
        button[key="btn_no_idea_custom"] * {
            color: #CBD5E1 !important;
            font-size: 1.25rem !important;
            font-weight: 600 !important;
        }
        </style>
        """)

        if st.button(
            "😭 我真的想不到嗚嗚嗚",
            key="btn_no_idea_custom",
            use_container_width=True,
        ):
            st.session_state.show_random_panel = not st.session_state.get(
                "show_random_panel", False
            )

        if st.session_state.get("show_random_panel", False):
            st.markdown(
                "<p style='color:#F4EEDD !important; font-size:0.95rem; margin-top:8px;'>請選擇分類或按「隨便」，直接為你開箱命定電影：</p>",
                unsafe_allow_html=True,
            )

            genres_map = {
                "🎭 劇情": 18,
                "💥 動作": 28,
                "😂 喜劇": 35,
                "👻 恐怖": 27,
                "🚀 科幻": 878,
                "💕 愛情": 10749,
            }

            g_cols = st.columns(3)
            random_selected_movie = None

            for i, (g_name, g_id) in enumerate(genres_map.items()):
                with g_cols[i % 3]:
                    if st.button(
                        g_name, key=f"btn_g_{g_id}", use_container_width=True
                    ):
                        with st.spinner("🎲 抽牌中..."):
                            random_selected_movie = get_random_movie_by_genre(
                                g_id
                            )

            st.write("")
            if st.button("🎲 隨便", key="btn_random_any", use_container_width=True, type="primary"):
                with st.spinner("🎲 隨機抽選中..."):
                    random_selected_movie = get_random_movie_by_genre(None)

            if random_selected_movie:
                st.session_state.selected_movie_info = random_selected_movie
                st.session_state.do_search = False
                st.session_state.show_recommend_section = False

    # 展示「隨機抽中的電影」
    if st.session_state.get("selected_movie_info") and not st.session_state.do_search:
        movie_info = st.session_state.selected_movie_info
        st.markdown("<br>", unsafe_allow_html=True)
        _, info_col, _ = st.columns([1, 3, 1])
        with info_col:
            st.markdown(f"### 🎲 抽中了：{movie_info['title']}")
            c1, c2 = st.columns([1, 1.8])
            with c1:
                # 將海報與按鈕置於同一父級 wrapper 確保精準定位
                st.markdown('<div class="poster-card-wrapper">', unsafe_allow_html=True)
                st.markdown(
                    f"""
                    <div class="poster-container">
                        <div class="poster-wrapper">
                            <img src="{movie_info['poster']}">
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                
                # 專屬遮罩層 +Streamlit 原生按鈕
                st.markdown('<div class="badge-btn-overlay">', unsafe_allow_html=True)
                if st.button("就這部了！", key=f"btn_pick_random_poster_{movie_info['id']}"):
                    show_selection_success_dialog(movie_info['title'])
                st.markdown('</div></div>', unsafe_allow_html=True)

            with c2:
                st.markdown(
                    f"**🌐 電影原名：** {movie_info['original_title']}"
                )
                st.markdown(
                    f"**⭐ TMDb 評分：** {movie_info['vote_average']} / 10"
                )
                st.markdown(f"**⏱️ 片長：** {movie_info['runtime']}")
                st.markdown(f"**🏷️ 類型：** {movie_info['genres']}")
                st.markdown(f"**🎬 導演：** {movie_info['director']}")
                st.markdown(f"**👥 主要演員：** {movie_info['actors']}")
                st.markdown(
                    f"**📺 台灣串流：** {movie_info['providers']}"
                )
                st.markdown("**📝 劇情簡介：**")
                st.write(movie_info["overview"])

            st.markdown("<br>", unsafe_allow_html=True)
            if st.button(
                "🎥 RECOMMEND SIMILAR FILMS",
                key="btn_rec_similar_random",
                use_container_width=True,
                type="primary",
            ):
                st.session_state.show_recommend_section = True
                st.session_state.current_recommendations = get_recommendations(
                    movie_info["id"], source_movie=movie_info
                )
                st.session_state.refresh_count = 0
                st.rerun()

    elif st.session_state.do_search and search_input.strip():
        search_results = search_movie(search_input.strip())

        if not search_results:
            st.warning("未找到相關電影，請調整關鍵字。")
        else:
            _, select_box_col, _ = st.columns([1, 2, 1])
            with select_box_col:
                options = {
                    f"{to_tw(m['title'])} ({m.get('release_date', '')[:4]})": m[
                        "id"
                    ]
                    for m in search_results[:5]
                }
                selected_option = st.selectbox(
                    "請確認選擇電影：", list(options.keys())
                )
                selected_id = options[selected_option]

            movie_info = get_movie_details(selected_id)
            st.session_state.selected_movie_info = movie_info

            st.markdown("<br>", unsafe_allow_html=True)

            _, info_col, _ = st.columns([1, 3, 1])
            with info_col:
                st.markdown(f"### 🎬 {movie_info['title']}")
                c1, c2 = st.columns([1, 1.8])
                with c1:
                    st.markdown('<div class="poster-card-wrapper">', unsafe_allow_html=True)
                    st.markdown(
                        f"""
                        <div class="poster-container">
                            <div class="poster-wrapper">
                                <img src="{movie_info['poster']}">
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    st.markdown('<div class="badge-btn-overlay">', unsafe_allow_html=True)
                    if st.button("就這部了！", key=f"btn_pick_search_poster_{movie_info['id']}"):
                        show_selection_success_dialog(movie_info['title'])
                    st.markdown('</div></div>', unsafe_allow_html=True)

                with c2:
                    st.markdown(
                        f"**🌐 電影原名：** {movie_info['original_title']}"
                    )
                    st.markdown(
                        f"**⭐ TMDb 評分：** {movie_info['vote_average']} / 10"
                    )
                    st.markdown(f"**⏱️ 片長：** {movie_info['runtime']}")
                    st.markdown(f"**🏷️ 類型：** {movie_info['genres']}")
                    st.markdown(f"**🎬 導演：** {movie_info['director']}")
                    st.markdown(f"**👥 主要演員：** {movie_info['actors']}")
                    st.markdown(
                        f"**📺 台灣串流：** {movie_info['providers']}"
                    )
                    st.markdown("**📝 劇情簡介：**")
                    st.write(movie_info["overview"])

                st.markdown("<br>", unsafe_allow_html=True)

                if st.button(
                    "🎥 RECOMMEND SIMILAR FILMS",
                    key="btn_rec_similar_search",
                    use_container_width=True,
                    type="primary",
                ):
                    st.session_state.show_recommend_section = True
                    st.session_state.current_recommendations = get_recommendations(
                        movie_info["id"], source_movie=movie_info
                    )
                    st.session_state.refresh_count = 0
                    st.rerun()

    # === RECOMMENDED FILMS 推薦區塊 ===
    if st.session_state.show_recommend_section:
        st.markdown("<br><hr>", unsafe_allow_html=True)

        st.markdown('<div id="rec-target"></div>', unsafe_allow_html=True)

        components.html(
            """
            <script>
                setTimeout(function() {
                    var element = window.parent.document.getElementById("rec-target");
                    if (element) {
                        element.scrollIntoView({ behavior: 'smooth', block: 'start' });
                    }
                }, 100);
            </script>
            """,
            height=0,
        )

        st.markdown(
            '<div class="recommend-header-title">SELECTED RECOMMENDATIONS</div>',
            unsafe_allow_html=True,
        )

        recommendations = st.session_state.current_recommendations

        if not recommendations:
            st.info("暫無推薦項目。")
        else:
            st.markdown('<div class="film-appear">', unsafe_allow_html=True)
            rec_cols = st.columns(3)
            for idx, rec in enumerate(recommendations):
                with rec_cols[idx % 3]:
                    st.markdown('<div class="poster-card-wrapper">', unsafe_allow_html=True)
                    st.markdown(
                        f"""
                        <div class="poster-container">
                            <div class="poster-wrapper">
                                <div class="badge-score">🔥 {rec['match_score']}% 契合</div>
                                <img src="{rec['poster']}">
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                    st.markdown('<div class="badge-btn-overlay">', unsafe_allow_html=True)
                    if st.button("就這部了！", key=f"btn_pick_top_{rec['id']}"):
                        show_selection_success_dialog(rec['title'])
                    st.markdown('</div></div>', unsafe_allow_html=True)

                    st.markdown(
                        f'<div class="card-title-box"><h4>{rec["title"]}</h4></div>',
                        unsafe_allow_html=True,
                    )
                    st.markdown(
                        f'<div class="card-tag-box">📌 {rec["match_reason"]}</div>',
                        unsafe_allow_html=True,
                    )

                    if rec["provider_icons"]:
                        icons_html = "".join(
                            [
                                f'<img src="{url}" class="provider-icon">'
                                for url in rec["provider_icons"][:4]
                            ]
                        )
                        st.markdown(
                            f'<div class="provider-icons-row"><span style="font-size:0.8rem; color:#94A3B8;">可看平台：</span>{icons_html}</div>',
                            unsafe_allow_html=True,
                        )
                    else:
                        st.markdown(
                            '<div class="provider-icons-row"><span style="font-size:0.8rem; color:#64748B;">暫無串流資訊</span></div>',
                            unsafe_allow_html=True,
                        )

                    if st.button(
                        "VIEW MORE",
                        key=f"btn_rec_detail_{rec['id']}",
                        use_container_width=True,
                        type="secondary",
                    ):
                        show_movie_detail_modal(rec)

            st.markdown("</div>", unsafe_allow_html=True)

            st.markdown("<br>", unsafe_allow_html=True)
            _, refresh_col, _ = st.columns([1, 1, 1])
            with refresh_col:
                if st.button(
                    "不滿意嗎？換一批！",
                    key="btn_refresh_recommendations",
                    use_container_width=True,
                    type="primary",
                ):
                    st.session_state.refresh_count += 1

                    if st.session_state.refresh_count >= 3:
                        show_warning_dialog()
                    else:
                        current_source = st.session_state.selected_movie_info
                        st.session_state.current_recommendations = get_recommendations(
                            current_source["id"], source_movie=current_source
                        )
                        st.rerun()