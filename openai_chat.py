from openai import OpenAI
import tiktoken
import os
from rich import print

def num_tokens_from_messages(messages, model='gpt-4o-mini'):
  """Returns the number of tokens used by a list of messages.

  This implementation uses tiktoken. If `encoding_for_model` fails for the
  supplied model (some model names may not be registered in older tiktoken
  versions), it falls back to the common 'cl100k_base' encoding which is
  compatible with modern chat models. This prevents the function from hitting
  the exception branch and allows a sensible token estimate.
  """
  try:
      encoding = tiktoken.encoding_for_model(model)
  except Exception:
      # Fallback encoding used by OpenAI for recent models
      try:
          encoding = tiktoken.get_encoding("cl100k_base")
      except Exception:
          # As a last resort, re-raise a helpful error
          raise RuntimeError(f"Unable to determine encoding for model '{model}'. Please upgrade tiktoken or specify a known model name.")

  num_tokens = 0
  tokens_per_message = 4  # approximate overhead per message
  tokens_per_name = -1    # if there's a name field, role is usually omitted

  for message in messages:
      num_tokens += tokens_per_message
      for key, value in message.items():
          # value might not be a string (defensive), coerce to str
          num_tokens += len(encoding.encode(str(value)))
          if key == "name":
              num_tokens += tokens_per_name

  num_tokens += 2  # every reply is primed with <im_start>assistant
  return num_tokens
      

class OpenAiManager:
    
    def __init__(self):
        self.chat_history = [] # Stores the entire conversation
        try:
            self.client = OpenAI(api_key=os.environ['OPENAI_API_KEY'])
        except TypeError:
            exit("Ooops! You forgot to set OPENAI_API_KEY in your environment!")

    # Asks a question with no chat history
    def chat(self, prompt=""):
        if not prompt:
            print("Didn't receive input!")
            return

        # Check that the prompt is under the token context limit
        chat_question = [{"role": "user", "content": prompt}]
        if num_tokens_from_messages(chat_question) > 8000:
            print("The length of this chat question is too large for the GPT model")
            return

        print("[yellow]\nAsking ChatGPT a question...")
        completion = self.client.chat.completions.create(
          model="gpt-4o-mini",
          messages=chat_question
        )

        # Process the answer
        openai_answer = completion.choices[0].message.content
        print(f"[green]\n{openai_answer}\n")
        return openai_answer

    # Asks a question that includes the full conversation history
    def chat_with_history(self, prompt=""):
        if not prompt:
            print("Didn't receive input!")
            return

        # Add our prompt into the chat history
        self.chat_history.append({"role": "user", "content": prompt})

        # Check total token limit. Remove old messages as needed
        print(f"[coral]Chat History has a current token length of {num_tokens_from_messages(self.chat_history)}")
        while num_tokens_from_messages(self.chat_history) > 8000:
            self.chat_history.pop(1) # We skip the 1st message since it's the system message
            print(f"Popped a message! New token length is: {num_tokens_from_messages(self.chat_history)}")

        print("[yellow]\nAsking ChatGPT a question...")
        print(f"[yellow]\n Asking {self.chat_history}")
        
        completion = self.client.chat.completions.create(
          model="gpt-4o-mini",
          messages=self.chat_history
        )

        # Add this answer to our chat history
        self.chat_history.append({"role": completion.choices[0].message.role, "content": completion.choices[0].message.content})

        # Process the answer
        openai_answer = completion.choices[0].message.content
        print(f"[green]\n{openai_answer}\n")
        return openai_answer
   

if __name__ == '__main__':
    try:
        openai_manager = OpenAiManager()

        # CHAT TEST
        chat_without_history = openai_manager.chat("Hey ChatGPT what is 2 + 2? But tell it to me as Yoda")

        # CHAT WITH HISTORY TEST
        FIRST_SYSTEM_MESSAGE = {"role": "system", "content": "Act like you are Captain Jack Sparrow from the Pirates of Carribean movie series!"}
        FIRST_USER_MESSAGE = {"role": "user", "content": "Ahoy there! Who are you, and what are you doing in these parts? Please give me a 1 sentence background on how you got here."}
        openai_manager.chat_history.append(FIRST_SYSTEM_MESSAGE)
        openai_manager.chat_history.append(FIRST_USER_MESSAGE)

        while True:
            new_prompt = input("\nType out your next question Jack Sparrow, then hit enter: \n\n")
            openai_manager.chat_with_history(new_prompt)
    except Exception:
        import traceback
        traceback.print_exc()
        try:
            input("An error occurred. Press Enter to exit...")
        except Exception:
            pass
        