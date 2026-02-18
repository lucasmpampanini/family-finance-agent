from family_finance_agent.bootstrap import build_bot
from family_finance_agent.shared.config import Settings
from family_finance_agent.shared.logging import configure_logging


def main() -> None:
    settings = Settings()
    configure_logging(settings.log_level, settings.audit_log_file)

    bot = build_bot(settings)
    bot.run()


if __name__ == "__main__":
    main()
