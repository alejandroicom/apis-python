import anthropic
from dotenv import load_dotenv

load_dotenv()

client = anthropic.Anthropic()


conversacion = [
    {"role": "user", "content": "¿Qué es un ETL?"},
]

respuesta = client.messages.create(model="claude-haiku-5-5", max_tokens=500, system="Sos un asistente técnico. Respondé en español rioplatense, en no más de tres oraciones.", messages=conversacion)
print(respuesta.content[0].text)

# El modelo respondió: guardamos su respuesta en la conversación
conversacion.append({"role": "assistant", "content": respuesta.content})

# La persona hace una pregunta que depende de la anterior
conversacion.append({"role": "user", "content": "¿Y cuál es la diferencia con ELT?"})
print(" ")

respuesta = client.messages.create(model="claude-haiku-5-5", max_tokens=500, system="Sos un asistente técnico. Respondé en español rioplatense, en no más de tres oraciones.", messages=conversacion)
print(respuesta.content[1].text)

print()
print("Tokens de entrada:", respuesta.usage.input_tokens)
print("Tokens de salida:", respuesta.usage.output_tokens)
print("Motivo de corte:", respuesta.stop_reason)