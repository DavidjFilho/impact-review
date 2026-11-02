package com.example;

public class Main {
    public static void main(String[] args) {
        ShippingService shippingService = new ShippingService();
        CheckoutService checkoutService = new CheckoutService(shippingService);
        double total = checkoutService.calculateOrderTotal(100.0, 2.0, 10.0);
        System.out.println(total);
    }
}
