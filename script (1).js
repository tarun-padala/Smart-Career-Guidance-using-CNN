let existingData = [];
let backgrounds = [
    'https://wallpapercave.com/wp/wp4054026.jpg',
    'https://images.hdqwalls.com/wallpapers/nature-hd-sd.jpg',
    'https://i0.wp.com/picjumbo.com/wp-content/uploads/beautiful-nature-mountain-scenery-with-flowers-free-photo.jpg?w=2210&quality=70',
    'https://static.vecteezy.com/system/resources/previews/030/258/039/large_2x/beautiful-nature-wallpaper-hd-wallpaper-ai-generated-free-photo.jpg',
    'https://cdn.wallpapersafari.com/26/52/swIHGY.jpg'
];

setInterval(() => {
    const randomImage = backgrounds[Math.floor(Math.random() * backgrounds.length)];
    document.body.style.backgroundImage = `url(${randomImage})`;
}, 5000);

function changeBackground() {
    const randomImage = backgrounds[Math.floor(Math.random() * backgrounds.length)];
    document.body.style.backgroundImage = `url(${randomImage})`;
}

function handleSubmit(event) {
    event.preventDefault();
    let name = document.getElementById('name').value;
    let email = document.getElementById('email').value;
    let message = document.getElementById('message').value;

    if (!name || !email || !message) {
        alert("❌ Please Fill All The Details");
        return;
    }

    if (existingData.some(user => user.email === email)) {
        alert("🚨 This Email Already Exists In The System");
    } else {
        existingData.push({ name, email });
        alert("✅ Data Submitted Successfully! 🚀");

        // Clear form fields
        document.getElementById('name').value = "";
        document.getElementById('email').value = "";
        document.getElementById('message').value = "";
    }
}

async function fetchUserData() {
    const response = await fetch('https://jsonplaceholder.typicode.com/users');
    const users = await response.json();
    const randomUser = users[Math.floor(Math.random() * users.length)];

    document.getElementById('userName').innerText = randomUser.name;
    document.getElementById('userEmail').innerText = randomUser.email;
    document.getElementById('userCompany').innerText = randomUser.company.name;
    document.getElementById('userPhone').innerText = randomUser.phone;
    document.getElementById('userWebsite').innerText = randomUser.website;
}
