import os
import streamlit as st
import requests
import base64
import urllib.parse


def get_api_base_url():
    """Resolve FastAPI backend URL from env var, Streamlit secrets, or localhost."""
    env_url = os.getenv("API_BASE_URL")
    if env_url:
        return env_url.rstrip("/")
    try:
        secret_url = st.secrets.get("API_BASE_URL")
        if secret_url:
            return str(secret_url).rstrip("/")
    except Exception:
        pass
    return "http://localhost:8000"


API_BASE_URL = get_api_base_url()
REQUEST_TIMEOUT = 60

st.set_page_config(
    page_title="Simple Social",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS for cleaner UI
st.markdown(
    """
    <style>
        .block-container {
            padding-top: 2rem;
            padding-bottom: 3rem;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] {
            border-radius: 16px;
            box-shadow: 0 2px 10px rgba(0, 0, 0, 0.05);
            margin-bottom: 1.25rem;
        }
        .post-author {
            font-weight: 600;
            font-size: 0.98rem;
            margin-bottom: 0;
        }
        .post-date {
            color: #6b7280;
            font-size: 0.82rem;
            margin-top: 0;
        }
        .stButton > button {
            border-radius: 10px;
            font-weight: 500;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# Initialize session state
if "token" not in st.session_state:
    st.session_state.token = None
if "user" not in st.session_state:
    st.session_state.user = None


def get_headers():
    """Get authorization headers with token"""
    if st.session_state.token:
        return {"Authorization": f"Bearer {st.session_state.token}"}
    return {}


def format_api_error(response):
    """Return HTTP status code and error detail from a failed response."""
    try:
        body = response.json()
        detail = body.get("detail", body) if isinstance(body, dict) else body
    except ValueError:
        detail = response.text.strip() or response.reason or "Unknown error"
    return f"HTTP {response.status_code}: {detail}"


def login_page():
    _, center_col, _ = st.columns([1, 1.4, 1])

    with center_col:
        st.markdown(
            "<h1 style='text-align: center;'>✨ Simple Social</h1>",
            unsafe_allow_html=True,
        )
        st.markdown(
            "<p style='text-align: center; color: #6b7280; margin-bottom: 2rem;'>Share photos, videos, and moments with everyone.</p>",
            unsafe_allow_html=True,
        )

        with st.container(border=True):
            tab_login, tab_signup = st.tabs(["🔑 Login", "📝 Create Account"])

            with tab_login:
                with st.form("login_form", clear_on_submit=False):
                    email = st.text_input("Email", placeholder="you@example.com")
                    password = st.text_input(
                        "Password", type="password", placeholder="••••••••"
                    )
                    submit_login = st.form_submit_button(
                        "Login", type="primary", use_container_width=True
                    )

                if submit_login:
                    if not email or not password:
                        st.warning("Please enter both email and password.")
                    else:
                        try:
                            response = requests.post(
                                f"{API_BASE_URL}/auth/jwt/login",
                                data={"username": email, "password": password},
                                timeout=REQUEST_TIMEOUT,
                            )
                            if response.status_code == 200:
                                st.session_state.token = response.json()["access_token"]
                                user_response = requests.get(
                                    f"{API_BASE_URL}/users/me",
                                    headers=get_headers(),
                                    timeout=REQUEST_TIMEOUT,
                                )
                                if user_response.status_code == 200:
                                    st.session_state.user = user_response.json()
                                    st.rerun()
                                else:
                                    st.error(
                                        f"Failed to fetch user profile ({format_api_error(user_response)})."
                                    )
                            else:
                                st.error(f"Login failed ({format_api_error(response)}).")
                        except requests.exceptions.ConnectionError:
                            st.error(
                                f"Cannot reach the backend server at {API_BASE_URL}."
                            )
                        except requests.exceptions.RequestException as e:
                            st.error(f"Login request failed: {e}")

            with tab_signup:
                with st.form("signup_form", clear_on_submit=True):
                    new_email = st.text_input(
                        "Email", placeholder="you@example.com", key="signup_email"
                    )
                    new_password = st.text_input(
                        "Password",
                        type="password",
                        placeholder="Choose a strong password",
                        key="signup_pw",
                    )
                    submit_signup = st.form_submit_button(
                        "Sign Up", type="primary", use_container_width=True
                    )

                if submit_signup:
                    if not new_email or not new_password:
                        st.warning("Please fill out both fields.")
                    else:
                        try:
                            response = requests.post(
                                f"{API_BASE_URL}/auth/register",
                                json={"email": new_email, "password": new_password},
                                timeout=REQUEST_TIMEOUT,
                            )
                            if response.status_code == 201:
                                st.success(
                                    "Account created! Switch to the Login tab to sign in."
                                )
                            else:
                                st.error(
                                    f"Registration failed ({format_api_error(response)})."
                                )
                        except requests.exceptions.ConnectionError:
                            st.error(
                                f"Cannot reach the backend server at {API_BASE_URL}."
                            )
                        except requests.exceptions.RequestException as e:
                            st.error(f"Registration request failed: {e}")


def encode_text_for_overlay(text):
    """Encode text for ImageKit overlay - base64 then URL encode"""
    if not text:
        return ""
    base64_text = base64.b64encode(text.encode("utf-8")).decode("utf-8")
    return urllib.parse.quote(base64_text)


def create_transformed_url(original_url, transformation_params, caption=None):
    if caption:
        encoded_caption = encode_text_for_overlay(caption)
        text_overlay = f"l-text,ie-{encoded_caption},ly-N20,lx-20,fs-100,co-white,bg-000000A0,l-end"
        transformation_params = text_overlay

    if not transformation_params:
        return original_url

    parts = original_url.split("/")
    file_path = "/".join(parts[4:])
    base_url = "/".join(parts[:4])
    return f"{base_url}/tr:{transformation_params}/{file_path}"


def upload_page():
    _, center_col, _ = st.columns([0.5, 2, 0.5])

    with center_col:
        st.title("📸 Share Something")
        st.caption("Upload a photo or video to share with the feed.")

        with st.container(border=True):
            uploaded_file = st.file_uploader(
                "Choose media",
                type=["png", "jpg", "jpeg", "mp4", "avi", "mov", "mkv", "webm"],
            )

            if uploaded_file is not None:
                if uploaded_file.type.startswith("image"):
                    st.image(uploaded_file, caption="Preview", use_container_width=True)
                else:
                    st.video(uploaded_file)

            caption = st.text_area(
                "Caption",
                placeholder="Write a caption for your post...",
                height=100,
            )

            if st.button(
                "Share Post",
                type="primary",
                use_container_width=True,
                disabled=uploaded_file is None,
            ):
                with st.spinner("Uploading to feed..."):
                    try:
                        files = {
                            "file": (
                                uploaded_file.name,
                                uploaded_file.getvalue(),
                                uploaded_file.type,
                            )
                        }
                        data = {"caption": caption}
                        response = requests.post(
                            f"{API_BASE_URL}/upload",
                            files=files,
                            data=data,
                            headers=get_headers(),
                            timeout=REQUEST_TIMEOUT,
                        )
                        if response.status_code == 200:
                            st.toast("Posted successfully!", icon="✅")
                            st.success("Your post is live!")
                        else:
                            st.error(f"Upload failed ({format_api_error(response)}).")
                    except requests.exceptions.ConnectionError:
                        st.error(f"Cannot reach the backend server at {API_BASE_URL}.")
                    except requests.exceptions.RequestException as e:
                        st.error(f"Upload request failed: {e}")


def feed_page():
    _, center_col, _ = st.columns([0.5, 2, 0.5])

    with center_col:
        header_col, refresh_col = st.columns([4, 1])
        with header_col:
            st.title("🏠 Feed")
        with refresh_col:
            st.write("")
            if st.button("🔄 Refresh", use_container_width=True):
                st.rerun()

        try:
            response = requests.get(
                f"{API_BASE_URL}/feed", headers=get_headers(), timeout=REQUEST_TIMEOUT
            )
        except requests.exceptions.ConnectionError:
            st.error(
                f"Cannot reach the backend server at {API_BASE_URL}."
            )
            return
        except requests.exceptions.RequestException as e:
            st.error(f"Failed to load feed: {e}")
            return

        if response.status_code != 200:
            st.error(f"Failed to load feed ({format_api_error(response)}).")
            return

        posts = response.json().get("posts", [])

        if not posts:
            st.info("No posts yet! Head over to **Upload** to share the first one.")
            return

        for post in posts:
            with st.container(border=True):
                # Post header
                col1, col2 = st.columns([5, 1])
                with col1:
                    author = post.get("email") or "Unknown"
                    date_str = (post.get("created_at") or "")[:10]
                    st.markdown(
                        f"<p class='post-author'>@{author.split('@')[0]}</p>"
                        f"<p class='post-date'>{author} • {date_str}</p>",
                        unsafe_allow_html=True,
                    )
                with col2:
                    if post.get("is_owner", False):
                        if st.button(
                            "🗑️",
                            key=f"delete_{post['id']}",
                            help="Delete post",
                            use_container_width=True,
                        ):
                            try:
                                del_response = requests.delete(
                                    f"{API_BASE_URL}/posts/{post['id']}",
                                    headers=get_headers(),
                                    timeout=REQUEST_TIMEOUT,
                                )
                                if del_response.status_code == 200:
                                    st.toast("Post deleted!", icon="🗑️")
                                    st.rerun()
                                else:
                                    st.error(
                                        f"Failed to delete post ({format_api_error(del_response)})."
                                    )
                            except requests.exceptions.ConnectionError:
                                st.error(
                                    f"Cannot reach the backend server at {API_BASE_URL}."
                                )
                            except requests.exceptions.RequestException as e:
                                st.error(f"Delete request failed: {e}")

                # Media display
                caption = post.get("caption") or ""
                if post.get("file_type") == "image":
                    uniform_url = create_transformed_url(post["url"], "", caption)
                    st.image(uniform_url, use_container_width=True)
                else:
                    uniform_video_url = create_transformed_url(
                        post["url"], "w-400,h-200,cm-pad_resize,bg-blurred"
                    )
                    st.video(uniform_video_url)
                    if caption:
                        st.markdown(f"**{caption}**")


# Main app logic
if st.session_state.user is None:
    login_page()
else:
    with st.sidebar:
        st.markdown("## ✨ Simple Social")
        user_email = st.session_state.user.get("email", "")
        st.markdown(f"Signed in as:\n**{user_email}**")
        st.divider()

        page = st.radio(
            "Navigate",
            ["🏠 Feed", "📸 Upload"],
            label_visibility="collapsed",
        )

        st.divider()
        if st.button("🚪 Logout", use_container_width=True):
            st.session_state.user = None
            st.session_state.token = None
            st.rerun()

    if page == "🏠 Feed":
        feed_page()
    else:
        upload_page()
