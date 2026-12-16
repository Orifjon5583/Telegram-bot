#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Ubuntu VPS Xavfsizlik (Kiberhujumlardan himoya) va Avto-Tiklanish Skripti
# - UFW Firewall (SSH dan boshqa barcha kiruvchi portlarni yopadi)
# - Fail2Ban (SSH brute-force hujumchilarini avtomatik bloklaydi)
# - Kernel SYN-flood / DDoS / anti-spoofing himoyasi
# - Avtomatik OS xavfsizlik yangilanishlari (unattended-upgrades)
# - Maxfiy fayllar (.env, DB) ruxsatlarini qat'iylashtirish (chmod 600)
# - PM2 auto-restart va server qayta yonganda avtomatik ishga tushish (startup)
# - Har kuni 03:00 da bazaning avtomatik zaxira nusxasi (backup)
# ==============================================================================

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CURRENT_USER="$(whoami)"

echo "=== 1/7. Vaqt zonasi (Asia/Tashkent) va paketlarni yangilash ==="
sudo timedatectl set-timezone Asia/Tashkent
sudo apt-get update -y
sudo apt-get install -y ufw fail2ban unattended-upgrades

echo "=== 2/7. UFW Firewall sozlash (Faqat SSH ochiq, qolgan barcha portlar yopiq) ==="
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow OpenSSH
sudo ufw --force enable
sudo ufw status verbose

echo "=== 3/7. Fail2Ban (SSH brute-force hujumlarini avtomatik bloklash) ==="
sudo tee /etc/fail2ban/jail.local >/dev/null <<'EOF'
[DEFAULT]
bantime = 1h
findtime = 10m
maxretry = 5
backend = systemd

[sshd]
enabled = true
port = ssh
maxretry = 5
bantime = 2h
EOF
sudo systemctl enable fail2ban
sudo systemctl restart fail2ban

echo "=== 4/7. Kernel tarmoq himoyasi (SYN-flood / DDoS / IP spoofing) ==="
sudo tee /etc/sysctl.d/99-telegram-bot-security.conf >/dev/null <<'EOF'
# SYN-flood hujumlaridan himoya
net.ipv4.tcp_syncookies = 1
net.ipv4.tcp_max_syn_backlog = 2048
net.ipv4.tcp_synack_retries = 2

# IP spoofing dan himoya
net.ipv4.conf.all.rp_filter = 1
net.ipv4.conf.default.rp_filter = 1

# ICMP redirect va smurf hujumlaridan himoya
net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.default.accept_redirects = 0
net.ipv4.conf.all.send_redirects = 0
net.ipv4.icmp_echo_ignore_broadcasts = 1
net.ipv4.icmp_ignore_bogus_error_responses = 1
EOF
sudo sysctl --system >/dev/null

echo "=== 5/7. Avtomatik OS xavfsizlik yangilanishlari ==="
sudo dpkg-reconfigure -f noninteractive unattended-upgrades || true
sudo systemctl enable unattended-upgrades || true

echo "=== 6/7. Loyiha fayllari maxfiyligi (chmod 600) va kunlik DB zaxira (cron) ==="
chmod +x "${APP_DIR}/scripts/backup_db.sh" "${APP_DIR}/scripts/harden_server.sh"
[[ -f "${APP_DIR}/.env" ]] && chmod 600 "${APP_DIR}/.env"
mkdir -p "${APP_DIR}/database" "${APP_DIR}/logs" "${APP_DIR}/backups"
chmod 700 "${APP_DIR}/database" "${APP_DIR}/logs" "${APP_DIR}/backups"
find "${APP_DIR}/database" -type f -name "*.db" -exec chmod 600 {} +

# Har kuni 03:00 da avtomatik backup cron (bo'sh crontab bo'lsa ham xatosiz ishlaydi)
CRON_JOB="0 3 * * * ${APP_DIR}/scripts/backup_db.sh >> ${APP_DIR}/logs/backup.log 2>&1"
EXISTING_CRON="$(crontab -l 2>/dev/null || true)"
FILTERED_CRON="$(printf '%s\n' "${EXISTING_CRON}" | grep -v "scripts/backup_db.sh" || true)"
{
    [[ -n "${FILTERED_CRON}" ]] && printf '%s\n' "${FILTERED_CRON}"
    printf '%s\n' "${CRON_JOB}"
} | crontab -

# Darhol birinchi zaxira nusxani yaratish
"${APP_DIR}/scripts/backup_db.sh"

echo "=== 7/7. PM2 avto-tiklanish (ecosystem.config.js + server reboot startup) ==="
cd "${APP_DIR}"
pm2 delete telegram-feedback-bot 2>/dev/null || true
pm2 start ecosystem.config.js
pm2 save --force

# Server yiqilib qayta yonganda PM2 avtomatik ishga tushishi uchun systemd ulash
STARTUP_CMD="$(pm2 startup systemd -u "${CURRENT_USER}" --hp "${HOME}" | grep 'sudo ' || true)"
if [[ -n "${STARTUP_CMD}" ]]; then
    eval "${STARTUP_CMD}"
    pm2 save --force
fi

echo ""
echo "================================================================="
echo "✅ SERVER XAVFSIZLIK VA AVTO-TIKLANISH MUVAFFAQIYATLI SOZLANDI!"
echo "================================================================="
pm2 status
sudo fail2ban-client status sshd || true
