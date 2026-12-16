workspace "Order-to-Cash" "Synthetic B2B distribution landscape" {

    model {
        customer = person "B2B customer" "Submits an order and expects fulfilment"
        sales = person "Sales Operations" "Reviews held orders"
        warehouse = person "Warehouse Operations" "Manages physical fulfilment"
        finance = person "Finance Operations" "Owns payment exceptions"

        portal = softwareSystem "Order portal" "Owns intake and outbound intent" {
            ui = container "Web UI" "Customer and sales operator interface" "Web"
            api = container "Order API" "Validates intake shape and records order intent" "HTTP service"
            db = container "Portal database" "Intake, review state and outbound intent; not ERP order authority" "Relational database"
            relay = container "Integration worker" "Submits committed intent and reconciles ERP outcomes" "Worker"
        }
        erp = softwareSystem "ERP" "Owns sales orders, billing and accounting state"
        wms = softwareSystem "Warehouse system" "Owns physical fulfilment execution records"
        bank = softwareSystem "Bank feed" "Supplies payment evidence"

        customer -> ui "Submits order" "HTTPS"
        sales -> ui "Reviews held orders" "HTTPS"
        ui -> api "Creates intake and requests state" "HTTPS/JSON"
        api -> db "Stores and reads intake state" "SQL"
        relay -> db "Reads pending intent and records outcome" "SQL"
        relay -> erp "Submits order intent and queries outcome" "Approved interface; TBD"
        erp -> wms "Releases fulfilment request" "Approved interface; TBD"
        warehouse -> wms "Manages and confirms physical execution"
        wms -> erp "Provides shipment confirmation" "Approved interface; TBD"
        bank -> erp "Provides payment advice" "Approved interface; TBD"
        finance -> erp "Reconciles payment exceptions"
    }

    views {
        systemLandscape "Landscape" {
            include *
            autoLayout lr
        }
        systemContext portal "PortalContext" {
            include *
            autoLayout lr
        }
        container portal "PortalContainers" {
            include *
            autoLayout lr
        }
        styles {
            element "Person" {
                shape Person
                background #334155
                color #ffffff
            }
            element "Software System" {
                background #155e75
                color #ffffff
            }
            element "Container" {
                background #0e7490
                color #ffffff
            }
        }
    }
}
