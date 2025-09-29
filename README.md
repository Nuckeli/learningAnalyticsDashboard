## Learning Analytics Dashboard

This repository contains a solution for the course "LA Dashboards" at Humboldt-Universität zu Berlin. It contains two docker images:
* `mariadb` - containing OULAD dataset as a database
* `llama.dashboard` - Learning Analytics Dashboard in Python

The basic configuration is contained in `docker-compose.yml`. 

To run example execute:
``` {bash}
docker-compose up
```


When developing the container - you need to rebuild the container image every time you change the content.

``` {bash}
docker-compose up --build <service_name>
```
