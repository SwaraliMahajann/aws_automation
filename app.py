import streamlit as st
from agent import respond, execute_final_plan, get_user_inputs_summary

# Page configuration
st.set_page_config(page_title="AWS-OPS Assistant", layout="wide")

# Centered title using HTML and CSS
st.markdown("""
    <h1 style='text-align: center;'>☁ AWS-OPS Assitant </h1>
""", unsafe_allow_html=True)

# Welcome message
st.markdown("""
    <div style='text-align: center; font-size: 18px;'>
        👋 Welcome to the AWS-OPS Assistant! <br>
        Type a request to create or manage AWS resources.
    </div>
    <br>
""", unsafe_allow_html=True)

# Display list of supported operations
st.markdown("""
### 🔧 Supported AWS Operations:
- **IAM**
- **VPC**
- **EC2**
- **NLB**
- **S3**
""")

# Session state initialization
if "chat" not in st.session_state:
    st.session_state.chat = []
    st.session_state.ready = False
    st.session_state.approved = False
    st.session_state.last_response = ""

# Add a new message and get bot response
def add_message(user_msg):
    st.session_state.chat.append(("user", user_msg))

    reply = respond(user_msg)

    if reply is None:
        reply = "🤖 Sorry, something went wrong. Please try again."

    st.session_state.chat.append(("bot", reply))
    st.session_state.last_response = reply

    if isinstance(reply, str) and "✅ All info collected" in reply:
        st.session_state.ready = True

    st.rerun()

# Chat history display
for role, msg in st.session_state.chat:
    with st.chat_message(role):
        st.markdown(msg)

# Chat input
msg = st.chat_input("Create any AWS operation...")
if msg:
    add_message(msg)

# Show approval and execution
if st.session_state.ready and not st.session_state.approved:
    st.success("✅ All information collected.")

    st.markdown("### 📋 Summary of Provided Information")
    st.markdown(get_user_inputs_summary(), unsafe_allow_html=True)

    if st.button("✅ Approve and Execute"):
        st.session_state.approved = True
        with st.spinner("Executing..."):
            result = execute_final_plan()
            st.text_area("Output:", result, height=300)

elif st.session_state.approved:
    st.success("✅ Execution completed. You can continue giving commands or start a new session.")
