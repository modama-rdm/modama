# nginx for the Nextcloud domain, with the landing page built in. Its configuration
# is mounted by the compose files, as before; see cloudproxy.nginx.conf.
#
# Built from deploy/landingpage/ as the context, so that everything in it is served
# and nothing else is.
#
# The landing page used to be mounted from the checkout. A file that git wrote while
# the umask was 077 then had no read permission for the nginx worker, which runs as
# the user nginx, and the page answered 403. Here the files belong to root and are
# made readable for everyone, whatever their permissions were in the checkout the
# image was built from.
FROM nginx:latest

# Only the landing page, as with the mount: not the image's own welcome and error pages
RUN rm -r /usr/share/nginx/html
COPY . /usr/share/nginx/html/
RUN chmod -R a+rX /usr/share/nginx/html
