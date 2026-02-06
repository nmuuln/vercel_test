import os
from typing import Optional

from dotenv import load_dotenv

from src.adk_app.agent import build_agent
from src.adk_app.session_service import SessionService


def run_conversation(initial_user_message: Optional[str] = None) -> None:
    """Run interactive conversation with OpenAI agent."""
    user_id = "local-user"
    session_id = "session-1"

    # Initialize agent and session service
    agent = build_agent()
    session_service = SessionService(db_path="data/agent_sessions.db")

    # Create session if it doesn't exist
    if not session_service.has_session(user_id, session_id):
        session_service.create_session(user_id, session_id, language="mn")
        print("New session created.")

    print("Conversation started. Type 'quit' or 'exit' to end.\n")

    def dispatch(message: str):
        """Send message to agent and print response."""
        # Get conversation history
        history = session_service.get_messages(user_id, session_id)
        history.append({"role": "user", "content": message})

        # Run agent
        try:
            response = agent.run(messages=history)
            assistant_response = response.get("content", "")

            # Save response to session
            session_service.add_message(user_id, session_id, response)

            # Print response
            if assistant_response:
                print("\nAgent>")
                print(assistant_response)
                print()
            else:
                print("\nAgent produced no response.")

            # Print any errors
            if "error" in response:
                print(f"\n[Error] {response['error']}")

        except Exception as e:
            print(f"\n[Error] Agent execution failed: {e}")
            import traceback
            traceback.print_exc()

    # Send initial message if provided
    if initial_user_message:
        print(f"You> {initial_user_message}")
        dispatch(initial_user_message)

    # Interactive loop
    while True:
        try:
            user_msg = input("You> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting conversation.")
            break

        if not user_msg:
            continue

        if user_msg.lower() in {"quit", "exit"}:
            print("Exiting conversation.")
            break

        dispatch(user_msg)


def main() -> None:
    """Entry point for CLI conversation."""
    load_dotenv()

    # Get initial topic from environment or start fresh
    initial_topic = os.getenv("TOPIC")

    if initial_topic:
        run_conversation(initial_topic)
    else:
        run_conversation()


if __name__ == "__main__":
    main()
