from pathlib import Path
from flask import Flask, jsonify, redirect, render_template, request

import dataFuncs
import modes
import problems

app = Flask(__name__)
currentUser = ""


@app.route("/")
def home_page():
    return render_template("index.html", active_page="home")


@app.route("/dataman")
def dataman_page():
    return render_template("dataman.html", active_page="dataman")


@app.route("/dashboard")
def dashboard_page():
    return render_template("dashboard.html", active_page="dashboard")


@app.route("/memorybank")
def memorybank_page():
    return render_template("memorybank.html", active_page="memorybank")



if __name__ == "__main__":
    app.run(debug=True)