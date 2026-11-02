package com.example;

public class CheckoutService {
    private final ShippingService shippingService;

    public CheckoutService(ShippingService shippingService) {
        this.shippingService = shippingService;
    }

    public double calculateOrderTotal(double itemsPrice, double weight, double distance) {
        double shipping = shippingService.calculateFee(weight, distance);
        return itemsPrice + shipping;
    }
}
