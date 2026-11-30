from flask import Flask, jsonify
app = Flask(__name__)

def register(checkout):
    @app.post("/orders/<order_id>/checkout")
    def do_checkout(order_id):
        return jsonify(charge_id=checkout.place(order_id))
