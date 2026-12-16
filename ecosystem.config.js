module.exports = {
  apps: [
    {
      name: "telegram-feedback-bot",
      script: "main.py",
      interpreter: ".venv/bin/python",
      cwd: __dirname,
      autorestart: true,
      watch: false,
      max_restarts: 100,
      min_uptime: "10s",
      exp_backoff_restart_delay: 500,
      max_memory_restart: "350M",
      kill_timeout: 5000,
      env: {
        PYTHONUNBUFFERED: "1",
        TZ: "Asia/Tashkent",
      },
    },
  ],
};
