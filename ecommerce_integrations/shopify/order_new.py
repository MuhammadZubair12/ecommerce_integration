import json
import frappe
from ecommerce_integrations.shopify.order import sync_sales_order, get_sales_order, cancel_order
from ecommerce_integrations.shopify.utils import create_shopify_log
from ecommerce_integrations.shopify.customer import ShopifyCustomer

def _parse_payload(payload):
    if payload is None:
        payload = frappe.local.form_dict or frappe.request.data
    if isinstance(payload, (bytes, str)):
        try:
            payload = json.loads(payload)
        except Exception:
            frappe.throw("Invalid JSON payload received")
    if not payload:
        frappe.throw("Empty payload received from Shopify")
    return payload

@frappe.whitelist(allow_guest=True)
def orders(payload=None, request_id=None):
    payload = _parse_payload(payload)
    try:
        sync_sales_order(payload, request_id=request_id)
    except Exception as e:
        create_shopify_log(status="Error", exception=e)
        frappe.throw(f"Shopify Orders Sync Error: {e}")

@frappe.whitelist(allow_guest=True)
def orders_paid(payload=None, request_id=None):
    payload = _parse_payload(payload)
    try:
        from ecommerce_integrations.shopify.order import create_order, SETTING_DOCTYPE

        frappe.set_user("Administrator")
        setting = frappe.get_doc(SETTING_DOCTYPE)
        order_id = payload.get("id")
        if not order_id:
            frappe.throw("Shopify Order ID not found in payload")

        so_name = frappe.db.get_value("Sales Order", { "shopify_order_id": order_id })
        if so_name:
            so = frappe.get_doc("Sales Order", so_name)
            if so.docstatus == 1:
                from ecommerce_integrations.shopify.invoice import create_sales_invoice
                create_sales_invoice(payload, setting, so)
            else:
                create_shopify_log(status="Invalid", message=f"Sales Order {so_name} is not submitted")
        else:
            sync_sales_order(payload, request_id=request_id)
    except Exception as e:
        create_shopify_log(status="Error", exception=e)
        frappe.throw(f"Shopify Orders Paid Error: {e}")


@frappe.whitelist(allow_guest=True)
def orders_fulfilled(payload=None, request_id=None):
    payload = _parse_payload(payload)
    order_id = payload.get("id")
    if not order_id:
        frappe.throw("Shopify Order ID not found in payload")
    try:
        from ecommerce_integrations.shopify.order import get_sales_order, SETTING_DOCTYPE
        from ecommerce_integrations.shopify.fulfillment import create_delivery_note

        frappe.set_user("Administrator")
        setting = frappe.get_doc(SETTING_DOCTYPE)

        order_doc = get_sales_order(order_id)
        if order_doc:
            if order_doc.docstatus == 1:
                create_delivery_note(payload, setting, order_doc)
                create_shopify_log(status="Success", message=f"Order {order_id} fulfillment synced")
            else:
                create_shopify_log(status="Invalid", message=f"Sales Order {order_id} is not submitted")
        else:
            create_shopify_log(status="Invalid", message=f"Sales Order {order_id} does not exist")
    except Exception as e:
        create_shopify_log(status="Error", exception=e)
        frappe.throw(f"Shopify Order Fulfillment Error: {e}")


@frappe.whitelist(allow_guest=True)
def orders_update(payload=None, request_id=None):
    payload = _parse_payload(payload)
    try:
        sync_sales_order(payload, request_id=request_id)
    except Exception as e:
        create_shopify_log(status="Error", exception=e)
        frappe.throw(f"Shopify Order Update Error: {e}")

@frappe.whitelist(allow_guest=True)
def orders_cancelled(payload=None, request_id=None):
    payload = _parse_payload(payload)
    try:
        cancel_order(payload, request_id=request_id)
    except Exception as e:
        create_shopify_log(status="Error", exception=e)
        frappe.throw(f"Shopify Order Cancellation Error: {e}")

@frappe.whitelist(allow_guest=True)
def customers(payload=None, request_id=None):
    payload = _parse_payload(payload)
    try:
        customer_data = payload.get("customer") or payload
        customer_id = customer_data.get("id")
        if not customer_id:
            frappe.throw("Customer ID not found in payload")
        customer = ShopifyCustomer(customer_id=str(customer_id))
        customer.sync_customer(customer_data)
    except Exception as e:
        create_shopify_log(status="Error", exception=e)
        frappe.throw(f"Shopify Customer Sync Error: {e}")
