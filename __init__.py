self.custom_services = [
    CustomService(
        name='your_api_service',  # Give it a descriptive name
        port=3001,  # Your first service port
        host='localhost',  # or IP address if not local
        health_endpoint='/health',  # if you have a health endpoint
        restart_command='systemctl restart your-api-service',  # or pm2 restart api
        process_name='node'  # or 'python', 'java', etc.
    ),
    CustomService(
        name='your_web_service',
        port=3000,  # Your second service port
        health_endpoint='/',
        restart_command='pm2 restart web-service',
        process_name='node'
    ),
    CustomService(
        name='your_worker_service',
        port=8080,  # Your third service port
        health_endpoint='/status',
        restart_command='docker restart worker-container',  # adjust as needed
        process_name='python'
    )
]