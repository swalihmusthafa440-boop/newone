"""Default platform policy content for Zyru Mart."""


DEFAULT_POLICIES = {
    'privacy-policy': {
        'title': 'Privacy Policy',
        'sections': [
            [
                '1. Introduction',
                'This Privacy Policy explains how Zyru Mart collects, uses, stores, shares, and protects personal information when you browse, create an account, or place orders on the Zyru Mart platform.'
            ],
            [
                '2. Information Collected from Customers',
                'Depending on how you use Zyru Mart, we collect information you provide directly during registration, checkout, and support requests, as well as technical and transactional information generated when you use the platform.'
            ],
            [
                '3. Account Registration Information',
                'When you register or sign in (including via email/password or Google Sign-In), we collect your username, name, email address, and security-question verification details configured for account recovery.'
            ],
            [
                '4. Customer Contact Information',
                'We collect your phone or mobile number and notification email address so that shops and the platform can confirm orders, coordinate deliveries, and send order status updates.'
            ],
            [
                '5. Delivery Address and Location Information',
                'We collect your delivery address and, when you confirm a location on the map or grant location access, your latitude and longitude coordinates. These coordinates are used strictly to calculate road distance from the selected shop, verify delivery availability, and fulfil your order.'
            ],
            [
                '6. Order History',
                'We maintain records of your placed orders, purchased items, quantities, product subtotals, delivery distances, delivery charges, applied coupons, cancellation records, and refund requests.'
            ],
            [
                '7. Payment and Transaction Information',
                'We record your selected payment method (such as Cash on Delivery or supported digital methods), payment status, approved shop credit balances, and transaction references needed for order fulfilment and accounting.'
            ],
            [
                '8. How Customer Data Is Used',
                'Customer data is used to authenticate accounts, display participating shops and products, calculate accurate road-distance delivery charges, process and deliver orders, handle cancellations and refunds, send order notifications, prevent fraud, and comply with legal obligations.'
            ],
            [
                '9. Data Storage and Security',
                'We apply reasonable administrative, technical, and organizational safeguards—including encrypted transport (HTTPS), hashed passwords, and role-based access controls—to protect your data. No online system can guarantee absolute security.'
            ],
            [
                '10. Third-Party Service Providers',
                'We rely on trusted service providers for hosting, database storage, mapping and road-distance calculation (such as Google Maps Routes API), authentication, and order notifications. These providers process data only as required to deliver their services.'
            ],
            [
                '11. Data Sharing and Disclosure',
                'Order and delivery details are shared with the participating Shop Owner fulfilling your order and assigned delivery personnel. We do not sell customer personal information. Information may be disclosed where required by applicable law or lawful authority.'
            ],
            [
                '12. Customer Privacy Rights',
                'Subject to applicable law, you may access, review, update, or correct your account profile, saved delivery addresses, and contact details, or request clarification on how your data is processed.'
            ],
            [
                '13. Account Deletion Requests',
                'You may request deletion of your Zyru Mart account and associated personal data through customer support. We may verify your identity before processing the request and retain certain records where required by law or for active disputes.'
            ],
            [
                '14. Data Retention',
                'We retain personal and order records for as long as your account is active or as reasonably necessary to fulfil orders, maintain historical financial and tax records, resolve disputes, and meet legal obligations.'
            ],
            [
                '15. Contact Information for Privacy Questions',
                'If you have questions or requests regarding this Privacy Policy or your personal data, please reach out through the support contact channels published on the Zyru Mart platform.'
            ],
        ],
    },
    'terms-and-conditions': {
        'title': 'Terms & Conditions',
        'sections': [
            [
                '1. User Registration and Account Responsibilities',
                'By registering or using Zyru Mart, you agree to provide accurate account details, keep your login credentials and security answers confidential, and notify support if you suspect unauthorized access. You are responsible for activity carried out through your account.'
            ],
            [
                '2. Customer Responsibilities',
                'Customers must provide accurate delivery addresses, valid contact phone numbers, and precise map coordinates, and be available to receive orders at the specified location. Customers must not misuse coupons, submit fraudulent orders, or abuse platform features.'
            ],
            [
                '3. Shop Owner Responsibilities',
                'Each participating Shop Owner is an independent seller responsible for maintaining accurate shop location coordinates, product listings, prices, stock levels, delivery configurations, order preparation, fulfilment, and compliance with applicable laws and licences.'
            ],
            [
                '4. Product Pricing and Availability',
                'Product prices, descriptions, images, and stock availability are managed by individual Shop Owners and may change without prior notice. The product subtotal and delivery charges displayed at checkout apply to your order at the time of placement.'
            ],
            [
                '5. Order Placement',
                'Orders must meet the selected shop’s minimum order amount, distance-based minimum order amount (where applicable), and maximum delivery distance. Placing an order constitutes an offer to purchase from the participating shop.'
            ],
            [
                '6. Order Confirmation',
                'Orders are subject to review and confirmation by the fulfilling Shop Owner. If an item is unavailable or fulfilment is not possible, the shop may cancel or reject the order and notify you.'
            ],
            [
                '7. Payment Conditions',
                'Available payment methods (such as Cash on Delivery or approved store credit) are displayed at checkout. You agree to pay the final payable amount, which includes the product subtotal, applicable delivery charges, and any valid coupon discounts.'
            ],
            [
                '8. Delivery Conditions',
                'Delivery availability, distance limits, free delivery thresholds, and delivery charges are governed by the fulfilling shop’s configured delivery settings and calculated using road distance between the shop and your delivery location.'
            ],
            [
                '9. Cancellation Conditions',
                'Orders may be cancelled prior to shop processing or in accordance with the shop’s cancellation rules and the Zyru Mart Order Cancellation Policy.'
            ],
            [
                '10. Refund Conditions',
                'Eligible refunds for damaged, incorrect, missing items, or cancelled prepaid orders are governed by the Zyru Mart Refund Policy and applicable consumer protection laws.'
            ],
            [
                '11. Platform Responsibilities (Zyru Mart vs. Shop Owners)',
                'Zyru Mart operates as an online marketplace technology platform connecting customers with independent participating Shop Owners. Zyru Mart is responsible for platform availability, checkout calculation integrity, and policy enforcement, while individual Shop Owners are solely responsible for product quality, pricing, stock, preparation, and order fulfilment.'
            ],
            [
                '12. Prohibited Activities',
                'Users must not manipulate location coordinates, bypass delivery or minimum order rules, scrape platform data, interfere with security controls, upload unlawful content, or engage in fraudulent transactions.'
            ],
            [
                '13. Changes to Terms & Conditions',
                'Zyru Mart may update these Terms & Conditions from time to time. Updated terms take effect when published on this page with a revised update timestamp.'
            ],
        ],
    },
    'cancellation': {
        'title': 'Order Cancellation Policy',
        'sections': [
            [
                '1. Cancellation Before Processing',
                'Customers can cancel an order directly from their Order History while the order is still in Pending status (before the shop starts processing or confirms the order).'
            ],
            [
                '2. Cancellation After Processing Begins',
                'Once the shop confirms and begins processing an order, cancellation follows the fulfilling shop’s configured cancellation rules. Where permitted by the shop, customers may submit a cancellation request with a reason for Shop Owner review.'
            ],
            [
                '3. Dispatched and Delivered Orders',
                'Orders that have already been dispatched (Shipped) or Delivered are not eligible for ordinary cancellation.'
            ],
            [
                '4. Cancellation Records and Audit Trail',
                'Every cancellation or cancellation request records the cancellation reason, exact date and time, initiating user, and review outcome so customers and Shop Owners have a transparent cancellation history.'
            ],
            [
                '5. Shop-Initiated Cancellations',
                'If a Shop Owner cannot fulfil an order due to stock unavailability or operational constraints, the shop may cancel the order and record the reason.'
            ],
        ],
    },
    'return-refund': {
        'title': 'Refund Policy',
        'sections': [
            [
                '1. Eligible Refund Situations',
                'Refund requests may be submitted when delivered products are damaged, defective, incorrect, missing from the order, or when an eligible prepaid order is cancelled.'
            ],
            [
                '2. Damaged, Incorrect, or Missing Products',
                'If you receive a damaged, wrong, or incomplete order, submit a refund request from your Order History with the order ID, issue category, and a clear description of the problem.'
            ],
            [
                '3. Cancelled Prepaid Orders',
                'For eligible cancelled orders where payment was already collected, a refund record is created for review and settlement according to the payment method used.'
            ],
            [
                '4. Refund Eligibility and Review',
                'Authorized Shop Owners and Platform Administrators review each refund request against the order details, cancellation/delivery status, and supporting information before approving, processing, or rejecting the request.'
            ],
            [
                '5. Refund Status Tracking',
                'Customers can track the live status of their refund requests (Pending, Approved, Processing, Completed, or Rejected) directly in their order history.'
            ],
            [
                '6. Payment-Method-Dependent Refund Handling',
                'Refunds are handled according to the original payment method. Digital/prepaid refunds are returned to the original payment channel where supported, while Cash on Delivery refunds are settled through an agreed payout method coordinated by the shop or support team. Actual settlement timing depends on the respective bank or payment provider.'
            ],
        ],
    },
    'shipping-delivery': {
        'title': 'Delivery Information',
        'sections': [
            [
                '1. How Delivery Distance Is Calculated',
                'Delivery distance is calculated using actual road distance between the fulfilling shop’s registered coordinates and your confirmed delivery location coordinates via the Google Maps Routes API. Checkout is blocked if coordinates are missing or no valid route exists.'
            ],
            [
                '2. Default Delivery Charge Rules',
                'Under Zyru Mart’s standard configuration (which individual Shop Owners may customize for their shop): 0–350 metres is FREE; above 350 metres up to 1 KM is ₹10; above 1 KM up to 2.5 KM is ₹15.'
            ],
            [
                '3. Free Delivery Conditions',
                'Where free delivery is enabled by the shop: orders within 350 metres receive free delivery, and orders with a product subtotal of ₹300 or more within the maximum delivery distance also receive free delivery.'
            ],
            [
                '4. Minimum Order Amount',
                'The default minimum product order amount is ₹50. Orders below the shop’s minimum order amount cannot be placed.'
            ],
            [
                '5. Distance-Based Minimum Order Amount',
                'For delivery locations more than 1 KM away from the shop, the default minimum product order amount is ₹100. Orders below ₹100 for locations beyond 1 KM cannot be checked out.'
            ],
            [
                '6. Maximum Delivery Distance & Availability',
                'The default maximum delivery distance is 2.5 KM. Locations beyond a shop’s maximum delivery distance are outside the serviceable area and delivery checkout is disabled.'
            ],
            [
                '7. Delivery Tracking Information',
                'Once an order is placed, you can track its progress (Pending, Confirmed, Shipped, Delivered, or Cancelled) in My Orders.'
            ],
            [
                '8. Delayed or Unsuccessful Delivery',
                'Delivery times may vary due to traffic, weather, or shop preparation volume. If delivery cannot be completed because the customer is unreachable or the address is inaccurate, the shop or delivery personnel may contact you to coordinate next steps.'
            ],
        ],
    },
}
