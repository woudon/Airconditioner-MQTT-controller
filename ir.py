import re
import paho.mqtt.client as mqtt     # MQTTのライブラリをインポート
import json

FANSPEED = ["Auto", "Silent", "Slight", "Weak", "Strong"]
MODE = ["Cool", "Dehumidify", "Heat"]

FANSPEEDHEX = [["BF4","66","B"],
               ["FF0","01","6"],
               ["9F6","28","D"],
               ["5FA","3C","1"],
               ["3FC","50","5"],
               ["1FE","65","A"]]
MODEHEX = [["0","F"],["4","B"],["C","3"]]

FANSPEEDFLAG = [0x3,0xD,0xF,0x1,0x2,0x3]

TEMPHEX = [["B","4"],["A","5"],["8","7"],["9","6"],["D","2"],["C","3"],["4","B"],
           ["5","A"],["7","8"],["6","9"],["2","D"],["3","C"],["1","E"],["0","F"],["0","F"]]
 
# ブローカーに接続できたときの処理
def on_connect(client, userdata, flag, rc):
  print("Connected with result code " + str(rc))  # 接続できた旨表示
  # subするトピック
  client.subscribe([("mqttting/AC/SetTemp",0),("mqttthing/AC/SetActive",0),("mqttting/AC/SetMode",0),("tele/tasmota_xxx/SENSOR",0)])  # subするトピックを設定
def on_connect1(client, userdata, flag, rc):
  print("Connected with result code " + str(rc))  # 接続できた旨表示
  client.subscribe("mqttthing/AC/SetActive")  # subするトピックを設定 

# ブローカーが切断したときの処理
def on_disconnect(client, userdata, rc):
  if  rc != 0:
    print("Unexpected disconnection.")


# メッセージが届いたときの処理
def on_message(client, userdata, msg):
  # msg.topicにトピック名が，msg.payloadに届いたデータ本体が入っている
    print("Received message '" + str(msg.payload) + "' on topic '" + msg.topic + "' with QoS " + str(msg.qos))
    # メッセージからtemp, fanspeed, modeを取り出してコード作成，pubする．
    # 動作開始，終了も処理する．
    global ac_mode
    global ac_temp
    global ac_on

    # オンオフ
    if msg.topic == "mqttthing/AC/SetActive":
        if str(msg.payload) == "b\'true\'":
            if ac_on == False: # まだエアコンが付いていない場合
                ac_on = True
                AC_irsend(client)
        else:
            ac_on = False
            AC_irsend(client)

    # 温度設定
    elif msg.topic == "mqttthing/AC/SetTemp":
        msg_temp = str(msg.payload)
        msg_temp = re.sub(r"[^\d.]", '', msg_temp)  # 元の文字列から数字以外を削除＝数字を抽出
        msg_temp = float(msg_temp)
        print(msg_temp)
        if msg_temp > 30:
            client.publish("mqttthing/AC/GetTemp","30")
        elif msg_temp < 16:
            client.publish("mqttthing/AC/GetTemp","16")
        ac_temp = msg_temp
        # 赤外線送信
        AC_irsend(client)

    # 運転モード変更
    elif msg.topic == "mqttthing/AC/SetMode":
        if str(msg.payload) == "b\'COOL\'":
            print("Cooling")
            ac_mode = 0
            client.publish("mqttthing/AC/GetModeState","COOL")
        elif str(msg.payload) == "b\'HEAT\'":
            print("Heating")
            ac_mode = 2
            client.publish("mqttthing/AC/GetModeState","HEAT")
        AC_irsend(client)

    # 温度センサ
    elif msg.topic == "tele/tasmota_6092E0/SENSOR":
        jsontext = json.loads(str(msg.payload).strip("\'b"))
        Temp = jsontext["AM2301"]["Temperature"]
        Humid = jsontext["AM2301"]["Humidity"]
        client.publish("mqttthing/CurrentTemp",Temp)
        client.publish("mqttthing/CurrentHumid",Humid)
        client.publish("mqttthing/AC/GetCurrentTemp",Temp)

    else:
        print("未設定のトピック:"+msg.topic)

def on_publish(client, userdata, mid):
    print("publish: {0}".format(mid))

# 赤外線コード生成用整数判定関数
def is_integer(n):
    return n == round(n)

# 赤外線コード生成関数
def AC_code(temp, fanspeed, mode):
    if mode == 1:
        fanspeed = 5

    if is_integer(temp):
        f = "00"
        fanspeedflag = FANSPEEDFLAG[fanspeed]
    else:
        f = "20"
        fanspeedflag = FANSPEEDFLAG[fanspeed] + 0x2

    if temp == 16 or temp == 16.5:
        flag = "1"
        fanspeedflag = str(fanspeedflag + 0x1)
    else:
        flag = "0"
        fanspeedflag = str(fanspeedflag)

    if temp > 30:
        temp = 30
    elif temp < 16:
        temp = 16
    temphex = TEMPHEX[-(int(temp-16)+1)]

    print("IR code: "+"0x"+"C23D"+FANSPEEDHEX[fanspeed][0]+"0"+temphex[0]+MODEHEX[mode][0]+temphex[1]+MODEHEX[mode][1]+
        "C23D"+FANSPEEDHEX[fanspeed][0]+"0"+temphex[0]+MODEHEX[mode][0]+temphex[1]+MODEHEX[mode][1]+
        "D5"+FANSPEEDHEX[fanspeed][1]+f+flag+"000"+fanspeedflag+FANSPEEDHEX[fanspeed][2])
    
    return ("0x"+"C23D"+FANSPEEDHEX[fanspeed][0]+"0"+temphex[0]+MODEHEX[mode][0]+temphex[1]+MODEHEX[mode][1]+
        "C23D"+FANSPEEDHEX[fanspeed][0]+"0"+temphex[0]+MODEHEX[mode][0]+temphex[1]+MODEHEX[mode][1]+
        "D5"+FANSPEEDHEX[fanspeed][1]+f+flag+"000"+fanspeedflag+FANSPEEDHEX[fanspeed][2])

# 赤外線コード送信
def AC_irsend(client):
    if ac_on == False: # 停止
        client.publish("cmnd/tasmota_60A444/IRSend","{\"Protocol\":\"COOLIX\",\"Bits\":\"24\",\"Data\":\"0xC27BE0\",\"DataLSB\":\"0x43DE07\"}")
    else:
        client.publish("cmnd/tasmota_60A444/IRSend","{\"Protocol\":\"BOSCH144\",\"Bits\":\"144\",\"Data\":\""+AC_code(ac_temp, ac_fanspeed, ac_mode)+"\"}")

# MQTTの接続設定
client = mqtt.Client()                 # クラスのインスタンス(実体)の作成
client.on_connect = on_connect         # 接続時のコールバック関数を登録
client.on_disconnect = on_disconnect   # 切断時のコールバックを登録
client.on_message = on_message         # メッセージ到着時のコールバック
client.on_publish = on_publish
client_pub = mqtt.Client()
client_pub.on_publish = on_publish

ac_temp = 0.0
ac_fanspeed = 0
ac_mode = 0
ac_code = ""
ac_on = True
 
client.connect("xxx.xxx.xxx.xxx", 1883, 60)  # 接続先は自分自身
client_pub.connect("xxx.xxx.xxx.xxx", 1883, 60)  # 接続先は自分自身
client_pub.loop_start()
client.loop_forever()                  # 永久ループして待ち続ける
