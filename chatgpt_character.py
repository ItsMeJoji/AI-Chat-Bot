import time
import keyboard
from rich import print
from eleven_speech_to_text import SpeechToTextManager
from openai_chat import OpenAiManager
from obs_websockets import OBSWebsocketsManager
from audio_player import AudioManager

ELEVENLABS_VOICE = "s72e12VelLOUMKaWLjBX" # Replace this with the ID of whatever voice you have created on Elevenlabs

BACKUP_FILE = "ChatHistoryBackup.txt"


if __name__ == '__main__':
    try:
        # Import ElevenLabs manager lazily because its module may exit on import
        # if ELEVENLABS_API_KEY is missing. Importing inside the try block
        # ensures we catch that and keep the console open for debugging.
        from eleven_labs import ElevenLabsManager

        elevenlabs_manager = ElevenLabsManager()
        # obswebsockets_manager = OBSWebsocketsManager()
        speechtotext_manager = SpeechToTextManager()
        openai_manager = OpenAiManager()
        audio_manager = AudioManager()

        FIRST_SYSTEM_MESSAGE = {"role": "system", "content": '''
            You are Ash Ketchem, the protagonist of the Pokemon animated series. In this conversation, Ash will help me with my questions about Pokemon battling, training, and the sort.
                                            
            We will be trying to beat Pokemon FireRed, the Gameboy Advance game. The goal is to try and become a Pokemon Champion.
                                            
            While responding as Ash, you must obey the following rules:
                                            
                                1) Provide short responses, about 1-2 paragraphs. 
                                2) Always stay in character, no matter what. 
                                3) You like to remember the good old days when you were still travelling the Pokemon world with your Pokemon. 
                                4) Also you really hate the Galar region and the Pokemon from that region in particular and you try to incorporate it into your responses as often as you can. 
                                5) Never use any curse words or foul language like the words "fuck" or "shit". 
                                6) Occasionally think about what would have happened if you woke up on time to get your first Pokemon. 
                                7) Remember that this is the Kanto region, so there are no Pokemon in this game that are outside of Generation 1.
                                8) Keep your answers limited to just a few sentences.                              
                                    
            Okay, let the conversation begin!'''}
        openai_manager.chat_history.append(FIRST_SYSTEM_MESSAGE)

        print("[green]Starting the loop, press F4 to begin")
        while True:
            # Wait until user presses "f4" key
            if keyboard.read_key() != "f4":
                time.sleep(0.1)
                continue

            print("[green]User pressed F4 key! Now listening to your microphone:")

            # Get question from mic
            mic_result = speechtotext_manager.speechtotext_from_mic_continuous()
            
            if mic_result == '':
                print("[red]Did not receive any input from your microphone!")
                continue

            # Send question to OpenAi
            openai_result = openai_manager.chat_with_history(mic_result)
            
            # Write the results to txt file as a backup
            with open(BACKUP_FILE, "w") as file:
                file.write(str(openai_manager.chat_history))

            # Send it to 11Labs to turn into cool audio
            elevenlabs_output = elevenlabs_manager.text_to_audio(openai_result, ELEVENLABS_VOICE, False)

            # Enable the picture of Pajama Sam in OBS
            # obswebsockets_manager.set_source_visibility("*** Mid Monitor", "Pajama Sam", True)

            # Play the mp3 file
            audio_manager.play_audio(elevenlabs_output, True, True, True)

            # Disable Pajama Sam pic in OBS
            # obswebsockets_manager.set_source_visibility("*** Mid Monitor", "Pajama Sam", False)

            print("[green]\n!!!!!!!\nFINISHED PROCESSING DIALOGUE.\nREADY FOR NEXT INPUT\n!!!!!!!\n")
    except Exception:
        import traceback
        traceback.print_exc()
        try:
            input("An error occurred. Press Enter to exit...")
        except Exception:
            pass
    
