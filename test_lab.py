import requests
import os

def save_image(image_url):
    # Download the image
    response = requests.get(image_url)

    # Save the image to a file
    # check if file generated_picture.jpg already exists, if yes, save the new image as generated_picture_1.jpg
    # loop until a file name is found that does not exist
    file_name = "generated_picture.jpg"
    if os.path.exists(file_name):
        i = 1
        while os.path.exists(f"generated_picture_{i}.jpg"):
            i += 1
        file_name = f"generated_picture_{i}.jpg"

    with open(file_name, "wb") as file:
        file.write(response.content)

def main():
    image_url = "https://oaidalleapiprodscus.blob.core.windows.net/private/org-7L4mASNgQdp4jtxbi8qU1VRX/user-yJlMYKL4jb6dvRVo4eJKdPoz/img-yBF1EUCrE1buT9hTq8EWDgQR.png?st=2024-03-31T20%3A45%3A39Z&se=2024-03-31T22%3A45%3A39Z&sp=r&sv=2021-08-06&sr=b&rscd=inline&rsct=image/png&skoid=6aaadede-4fb3-4698-a8f6-684d7786b067&sktid=a48cca56-e6da-484e-a814-9c849652bcb3&skt=2024-03-31T00%3A15%3A28Z&ske=2024-04-01T00%3A15%3A28Z&sks=b&skv=2021-08-06&sig=QtIvHRQmn8mM3FRwkHznqRPO9hr9hHLtiTAZwxNOUQ4%3D"

    save_image(image_url)