import speech_recognition as sr
from coppeliasim_zmqremoteapi_client import RemoteAPIClient
import time
import threading

# Conexão com o CoppeliaSim
client = RemoteAPIClient()
sim = client.getObject('sim')
print("Conectado ao CoppeliaSim")

# Obter handles dos motores e sensores
left_motor = sim.getObject('/motor_esquerdo')
right_motor = sim.getObject('/motor_direito')
proxy_tras = sim.getObject('/proxy_tras')
proxy_tras1 = sim.getObject('/proxy_tras1')

# Variáveis globais para o estado da cadeira
state_lock = threading.Lock()
is_moving_backwards = False
stop_listening_callback = None
is_active = False # Variável para controlar se a cadeira está em modo de comando

# Garantir que inicie parado
sim.setJointTargetVelocity(left_motor, 0.0)
sim.setJointTargetVelocity(right_motor, 0.0)

# Função para aplicar velocidades
def set_speed(left, right):
    sim.setJointTargetVelocity(left_motor, left)
    sim.setJointTargetVelocity(right_motor, right)

def obstaculo_atras():
    """Retorna True se qualquer sensor traseiro detectar obstáculo a < 0.20 m"""
    res1, dist1, _, _, _ = sim.readProximitySensor(proxy_tras)
    res2, dist2, _, _, _ = sim.readProximitySensor(proxy_tras1)
    dist1 = dist1 if res1 else 1.0
    dist2 = dist2 if res2 else 1.0
    return (dist1 < 0.20) or (dist2 < 0.20)

def callback(recognizer, audio):
    """Função chamada quando o comando de voz é reconhecido"""
    global is_moving_backwards
    global stop_listening_callback
    global is_active
    try:
        comando = recognizer.recognize_google(audio, language='pt-BR').lower()
        print(f"Você disse: {comando}")
        
        with state_lock:
            # Lógica para ativar o sistema com a palavra "iniciar"
            if 'iniciar' in comando and not is_active:
                is_active = True
                print("Sistema ativado. Aguardando comandos de movimento.")
                set_speed(0.0, 0.0)
                return
            
            # Lógica para parar o sistema com a palavra "parar"
            if 'parar' in comando and is_active:
                is_active = False
                is_moving_backwards = False
                print("Sistema desativado. Aguardando a palavra 'iniciar' para reiniciar.")
                set_speed(0.0, 0.0)
                return

            # Apenas obedece aos comandos se estiver ativo
            if is_active:
                if 'atrás' in comando or 'atras' in comando:
                    print("Movendo para trás...")
                    set_speed(10.0, 10.0)
                    is_moving_backwards = True
                
                elif 'frente' in comando:
                    is_moving_backwards = False
                    set_speed(-10.0, -10.0)
                elif 'esquerda' in comando:
                    is_moving_backwards = False
                    set_speed(0.1, -0.1)
                elif 'direita' in comando:
                    is_moving_backwards = False
                    set_speed(-0.1, 0.1)
                elif 'parar' in comando:
                    is_moving_backwards = False
                    set_speed(0.0, 0.0)
                elif 'sair' in comando:
                    is_moving_backwards = False
                    set_speed(0.0, 0.0)
                    if stop_listening_callback:
                        stop_listening_callback(wait_for_stop=False)
                    return

                else:
                    print("Comando não reconhecido.")

    except sr.UnknownValueError:
        print("Não entendi. Repita por favor.")
    except sr.RequestError as e:
        print(f"Erro no serviço de voz: {e}")

# Inicializa o reconhecimento de voz
recon = sr.Recognizer()
mic = sr.Microphone()
print("\n Sistema inicializado. Aguardando a palavra 'iniciar'.")
stop_listening_callback = recon.listen_in_background(mic, callback)

# Loop principal de controle da cadeira
while True:
    # Loop responsável pela verificação de obstáculo
    with state_lock:
        if is_active and is_moving_backwards and obstaculo_atras():
            set_speed(0.0, 0.0)
            print("Parada de segurança: obstáculo detectado a menos de 20 cm atrás!")
            is_moving_backwards = False

    time.sleep(0.05) # Pausa curta para não sobrecarregar o processador