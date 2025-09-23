from typing import Optional, Union, Any
from flask import Flask, request, render_template
from flask.wrappers import Response
import os
import random
import redis
import socket
import sys

app: Flask = Flask(__name__)

# Load configurations from environment or config file
app.config.from_pyfile('config_file.cfg')

button1: str
if ("VOTE1VALUE" in os.environ and os.environ['VOTE1VALUE']):
    button1 = os.environ['VOTE1VALUE']
else:
    button1 = str(app.config['VOTE1VALUE'])

button2: str
if ("VOTE2VALUE" in os.environ and os.environ['VOTE2VALUE']):
    button2 = os.environ['VOTE2VALUE']
else:
    button2 = str(app.config['VOTE2VALUE'])

title: str
if ("TITLE" in os.environ and os.environ['TITLE']):
    title = os.environ['TITLE']
else:
    title = str(app.config['TITLE'])

# Redis configurations
redis_server: str = os.environ['REDIS']

# Redis Connection
r: Union[redis.StrictRedis[bytes], redis.Redis[bytes]]
try:
    if "REDIS_PWD" in os.environ:
        r = redis.StrictRedis(host=redis_server,
                        port=6379,
                        password=os.environ['REDIS_PWD'])
    else:
        r = redis.Redis(redis_server)
    r.ping()
except redis.ConnectionError:
    exit('Failed to connect to Redis, terminating.')

# Change title to host name to demo NLB
if app.config['SHOWHOST'] == "true":
    title = socket.gethostname()

# Init Redis
if not r.get(button1): r.set(button1,0)
if not r.get(button2): r.set(button2,0)

@app.route('/', methods=['GET', 'POST'])
def index() -> str:
    vote1: str
    vote2: str

    if request.method == 'GET':
        # Get current values
        vote1_bytes: Optional[bytes] = r.get(button1)
        vote2_bytes: Optional[bytes] = r.get(button2)
        vote1 = vote1_bytes.decode('utf-8') if vote1_bytes else '0'
        vote2 = vote2_bytes.decode('utf-8') if vote2_bytes else '0'

        # Return index with values
        return render_template("index.html", value1=int(vote1), value2=int(vote2), button1=button1, button2=button2, title=title)

    elif request.method == 'POST':
        if request.form['vote'] == 'reset':
            # Empty table and return results
            r.set(button1, 0)
            r.set(button2, 0)
            reset_vote1_bytes: Optional[bytes] = r.get(button1)
            reset_vote2_bytes: Optional[bytes] = r.get(button2)
            vote1 = reset_vote1_bytes.decode('utf-8') if reset_vote1_bytes else '0'
            vote2 = reset_vote2_bytes.decode('utf-8') if reset_vote2_bytes else '0'
            return render_template("index.html", value1=int(vote1), value2=int(vote2), button1=button1, button2=button2, title=title)
        else:
            # Insert vote result into DB
            vote: str = request.form['vote']
            r.incr(vote, 1)

            # Get current values
            incr_vote1_bytes: Optional[bytes] = r.get(button1)
            incr_vote2_bytes: Optional[bytes] = r.get(button2)
            vote1 = incr_vote1_bytes.decode('utf-8') if incr_vote1_bytes else '0'
            vote2 = incr_vote2_bytes.decode('utf-8') if incr_vote2_bytes else '0'

            # Return results
            return render_template("index.html", value1=int(vote1), value2=int(vote2), button1=button1, button2=button2, title=title)

    # Default return (should not reach here due to method restrictions)
    return render_template("index.html", value1=0, value2=0, button1=button1, button2=button2, title=title)

if __name__ == "__main__":
    app.run()
