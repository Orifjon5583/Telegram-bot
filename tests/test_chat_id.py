import sys
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock

# Root papkani sys.path ga qo'shish
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from handlers.chat_id import extract_chat_details

def test_chat_id_extractor():
    print("=== CHAT ID MODULI TESTLARI ===")

    # 1. Forwarded from Channel (using forward_origin MessageOriginChannel)
    msg_channel = MagicMock()
    msg_channel.forward_origin = MagicMock()
    msg_channel.forward_origin.type = "channel"
    msg_channel.forward_origin.chat = MagicMock(
        id=-1001987654321,
        type="channel",
        title="Dasturchilar Kanali",
        username="dev_channel",
    )
    msg_channel.forward_origin.message_id = 456
    msg_channel.forward_origin.date = datetime(2026, 11, 16, 15, 30)
    msg_channel.message_id = 999

    chat_id, c_type, title, username, m_id, d_str, u_id, u_name = extract_chat_details(msg_channel)
    assert chat_id == -1001987654321, f"Expected channel id -1001987654321, got {chat_id}"
    assert c_type == "channel"
    assert title == "Dasturchilar Kanali"
    assert username == "dev_channel"
    assert m_id == 456
    assert d_str == "16.11.2026 15:30"
    print("[OK] 1. Kanaldan forward qilingan xabar aniqlandi.")

    # 2. Forwarded from User (MessageOriginUser)
    msg_user = MagicMock()
    msg_user.forward_origin = MagicMock()
    msg_user.forward_origin.type = "user"
    msg_user.forward_origin.sender_user = MagicMock(
        id=777888999,
        full_name="Bobur Mirzo",
        username="bmirzo",
    )
    msg_user.forward_origin.date = datetime(2026, 11, 16, 12, 0)
    msg_user.message_id = 12

    chat_id, c_type, title, username, m_id, d_str, u_id, u_name = extract_chat_details(msg_user)
    assert chat_id == 777888999
    assert c_type == "private"
    assert title == "Bobur Mirzo"
    assert username == "bmirzo"
    assert u_id == 777888999
    print("[OK] 2. Foydalanuvchidan forward qilingan xabar aniqlandi.")

    # 3. Forwarded with Hidden User privacy (MessageOriginHiddenUser)
    msg_hidden = MagicMock()
    msg_hidden.forward_origin = MagicMock()
    msg_hidden.forward_origin.type = "hidden_user"
    msg_hidden.forward_origin.sender_user_name = "Maxfiy Foydalanuvchi"
    msg_hidden.forward_origin.date = datetime(2026, 11, 16, 10, 15)
    msg_hidden.message_id = 33

    chat_id, c_type, title, username, m_id, d_str, u_id, u_name = extract_chat_details(msg_hidden)
    assert "Yashirilgan" in str(chat_id)
    assert title == "Maxfiy Foydalanuvchi"
    assert username is None
    print("[OK] 3. Maxfiy profil (Hidden User) himoyasi to'g'ri qayta ishlandi.")

    # 4. Direct message in Supergroup
    msg_group = MagicMock()
    msg_group.forward_origin = None
    msg_group.forward_from_chat = None
    msg_group.forward_from = None
    msg_group.chat = MagicMock(
        id=-1001234567890,
        type="supergroup",
        title="NOVA AI SCHOOL",
        username="nova_school",
    )
    msg_group.message_id = 125
    msg_group.date = datetime(2026, 11, 16, 14, 0)
    msg_group.from_user = MagicMock(
        id=555444333,
        full_name="Admin User",
        username="admin_user",
    )

    chat_id, c_type, title, username, m_id, d_str, u_id, u_name = extract_chat_details(msg_group)
    assert chat_id == -1001234567890
    assert c_type == "supergroup"
    assert title == "NOVA AI SCHOOL"
    assert username == "nova_school"
    assert m_id == 125
    print("[OK] 4. Guruh / Superguruh xabari to'g'ri aniqlandi.")

    print("\n=== CHAT ID BARCHA TESTLARI MUVAFFAQIYATLI O'TDI! ===")

if __name__ == "__main__":
    test_chat_id_extractor()
