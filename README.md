# tg-mirror
A tool for mirroring channels/chats from telegram using a bot account and keeping them up to date on a shedule.

## Setup
1. Initialize a virtual environment and install the dependencies:
```bash
python3 -m venv venv
source venv/bin/activate # Or venv/bin/activate.fish if you're a based fish user
pip install -r requirements.txt
```
2. Obtain a bot token and place it into a `.env` file created from the `.env.example` template:
```bash
cp .env.example .env
nano .env # Edit the environment variables, make sure to add a BOT_TOKEN and save the file
```

3. Run the script:
```bash
# source the environment variables first
source .env
# Run the main script
python main.py
```

4. Open the telegram bot and send the `/start` command to it. And you will be guided through the setup process.
