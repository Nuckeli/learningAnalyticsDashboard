#FROM python:3.9-slim-buster
FROM python
#RUN apt-get install python-mysqldb
RUN /usr/local/bin/python -m pip install --upgrade pip  
RUN wget https://downloads.mariadb.com/MariaDB/mariadb_repo_setup
RUN chmod +x mariadb_repo_setup
RUN ./mariadb_repo_setup 
#   --mariadb-server-version="mariadb-10.6"
RUN apt-get install -y libmariadb3 libmariadb-dev
WORKDIR /usr/src/app
ENV FLASK_APP=app.py
ENV FLASK_RUN_HOST=127.0.0.1
#Server will reload itself on file changes if in dev mode
ENV FLASK_ENV=development 
COPY requirements.txt requirements.txt
RUN pip install setuptools
RUN pip install --upgrade -r requirements.txt
COPY . .
#CMD ["flask", "run"]
CMD ["waitress-serve","--port=8282", "app:app"]
EXPOSE 8282
