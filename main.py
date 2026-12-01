
from fastapi import FastAPI, Depends, HTTPException, Request, Form
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

import models
import schemas
from database import engine, get_db

import requests
import json


# Create database tables
models.Base.metadata.create_all(bind=engine)


# Create FastAPI application
app = FastAPI(
    title="Travel and Tourism Information API",
    description="Explore tourist destinations in India",
    version="1.0"
)


# Connect CSS and static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Connect HTML templates
templates = Jinja2Templates(directory="templates")


# Website Home Page
@app.get("/")
def home(
    request: Request,
    city: str = "",
    db: Session = Depends(get_db)
):
    query = db.query(models.Destination)

    if city:
        query = query.filter(
            models.Destination.city.ilike(city)
        )

    destinations = query.all()

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "destinations": destinations,
            "city": city
        }
    )


# Add destination through website form
@app.post("/add-destination")
def add_destination_form(
    name: str = Form(...),
    city: str = Form(...),
    state: str = Form(...),
    country: str = Form("India"),
    famous_for: str = Form(""),
    description: str = Form(""),
    entry_fee: float = Form(0),
    db: Session = Depends(get_db)
):
    new_destination = models.Destination(
        name=name,
        city=city,
        state=state,
        country=country,
        famous_for=famous_for,
        description=description,
        entry_fee=entry_fee
    )

    db.add(new_destination)
    db.commit()

    return RedirectResponse(url="/", status_code=303)


# API Home
@app.get("/api")
def api_home():
    return {
        "message": "Welcome to Travel and Tourism API"
    }


# Get all destinations
@app.get(
    "/destinations",
    response_model=list[schemas.DestinationResponse]
)
def get_destinations(db: Session = Depends(get_db)):
    return db.query(models.Destination).all()


# Get destination by ID
@app.get(
    "/destinations/{destination_id}",
    response_model=schemas.DestinationResponse
)
def get_destination(
    destination_id: int,
    db: Session = Depends(get_db)
):
    destination = db.query(models.Destination).filter(
        models.Destination.id == destination_id
    ).first()

    if destination is None:
        raise HTTPException(
            status_code=404,
            detail="Destination not found"
        )

    return destination


# Search destination API
@app.get(
    "/search",
    response_model=list[schemas.DestinationResponse]
)
def search_destination(
    city: str,
    db: Session = Depends(get_db)
):
    return db.query(models.Destination).filter(
        models.Destination.city.ilike(city)
    ).all()


# Add destination API
@app.post(
    "/destinations",
    response_model=schemas.DestinationResponse
)
def add_destination(
    destination: schemas.DestinationCreate,
    db: Session = Depends(get_db)
):
    new_destination = models.Destination(
        **destination.model_dump()
    )

    db.add(new_destination)
    db.commit()
    db.refresh(new_destination)

    return new_destination


# Update destination API
@app.put(
    "/destinations/{destination_id}",
    response_model=schemas.DestinationResponse
)
def update_destination(
    destination_id: int,
    updated_data: schemas.DestinationCreate,
    db: Session = Depends(get_db)
):
    destination = db.query(models.Destination).filter(
        models.Destination.id == destination_id
    ).first()

    if destination is None:
        raise HTTPException(
            status_code=404,
            detail="Destination not found"
        )

    for key, value in updated_data.model_dump().items():
        setattr(destination, key, value)

    db.commit()
    db.refresh(destination)

    return destination


# Delete destination API
@app.delete("/destinations/{destination_id}")
def delete_destination(
    destination_id: int,
    db: Session = Depends(get_db)
):
    destination = db.query(models.Destination).filter(
        models.Destination.id == destination_id
    ).first()

    if destination is None:
        raise HTTPException(
            status_code=404,
            detail="Destination not found"
        )

    db.delete(destination)
    db.commit()

    return {
        "message": "Destination deleted successfully"
    }


# Get city coordinates using OpenStreetMap Nominatim
def get_city_coordinates(city):

    url = "https://nominatim.openstreetmap.org/search"

    params = {
        "q": f"{city}, India",
        "format": "jsonv2",
        "limit": 1
    }

    headers = {
        "User-Agent": "TravelTourismStudentProject/1.0"
    }

    try:
        response = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=15
        )

        print("Nominatim Status:", response.status_code)

        response.raise_for_status()

        data = response.json()

        if not data:
            raise HTTPException(
                status_code=404,
                detail=f"City not found: {city}"
            )

        latitude = float(data[0]["lat"])
        longitude = float(data[0]["lon"])

        return latitude, longitude

    except requests.RequestException as e:
        print("Nominatim Error:", repr(e))

        raise HTTPException(
            status_code=502,
            detail="Unable to find city coordinates. Please try again."
        )


# Get tourist places using OpenStreetMap Overpass API
@app.get("/api/places")
def get_tourist_places(
    city: str,
    category: str = "tourism.attraction",
    db: Session = Depends(get_db)
):

    allowed_categories = [
        "tourism.attraction",
        "tourism.sights",
        "accommodation.hotel"
    ]

    if category not in allowed_categories:
        raise HTTPException(
            status_code=400,
            detail="Invalid category"
        )

    city_name = city.strip()

    if not city_name:
        raise HTTPException(
            status_code=400,
            detail="Please enter a city name"
        )

    # STEP 1: Check SQLite cache first
    cached_places = db.query(models.TouristPlace).filter(
        models.TouristPlace.city.ilike(city_name),
        models.TouristPlace.category == category
    ).all()

    if cached_places:

        places = []

        for item in cached_places:

            places.append({
                "name": item.name,
                "address": item.address,
                "latitude": item.latitude,
                "longitude": item.longitude,
                "categories": json.loads(item.categories or "[]")
            })

        print(
            f"Returning {len(places)} places for "
            f"{city_name} from SQLite cache"
        )

        return {
            "city": city_name,
            "total_places": len(places),
            "places": places,
            "source": "SQLite Cache"
        }

    # STEP 2: If cache is empty, fetch from external API
    print(
        f"Cache miss for {city_name}. "
        "Fetching from OpenStreetMap."
    )

    lat, lon = get_city_coordinates(city_name)

    # Search within 5 km
    radius = 5000

    if category == "tourism.attraction":

        category_query = f"""
        nwr(around:{radius},{lat},{lon})["tourism"="attraction"];
        nwr(around:{radius},{lat},{lon})["historic"];
        """

    elif category == "tourism.sights":

        category_query = f"""
        nwr(around:{radius},{lat},{lon})["tourism"="viewpoint"];
        nwr(around:{radius},{lat},{lon})["tourism"="museum"];
        nwr(around:{radius},{lat},{lon})["tourism"="gallery"];
        """

    else:

        category_query = f"""
        nwr(around:{radius},{lat},{lon})["tourism"="hotel"];
        nwr(around:{radius},{lat},{lon})["tourism"="guest_house"];
        nwr(around:{radius},{lat},{lon})["tourism"="hostel"];
        nwr(around:{radius},{lat},{lon})["tourism"="motel"];
        """

    overpass_query = f"""
    [out:json][timeout:20];
    (
        {category_query}
    );
    out center tags;
    """

    # Primary and backup Overpass servers
    overpass_servers = [
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass-api.de/api/interpreter"
    ]

    headers = {
        "User-Agent": "TravelTourismStudentProject/1.0"
    }

    data = None

    for server in overpass_servers:

        try:
            print("Trying Overpass Server:", server)

            response = requests.post(
                server,
                data={"data": overpass_query},
                headers=headers,
                timeout=(5, 25)
            )

            print("Overpass Status:", response.status_code)

            response.raise_for_status()

            data = response.json()

            print("Overpass data received successfully")

            break

        except (requests.RequestException, ValueError) as e:

            print("Overpass Server Failed:", repr(e))

    if data is None:
        raise HTTPException(
            status_code=502,
            detail="Tourist places service is unavailable. Please try again later."
        )

    # STEP 3: Extract places and save in SQLite
    places = []

    for item in data.get("elements", []):

        tags = item.get("tags", {})

        name = tags.get("name")

        if not name:
            continue

        if "lat" in item:
            latitude = item.get("lat")
            longitude = item.get("lon")

        else:
            center = item.get("center", {})

            latitude = center.get("lat")
            longitude = center.get("lon")

        if latitude is None or longitude is None:
            continue

        address_parts = [
            tags.get("addr:street"),
            tags.get("addr:city"),
            tags.get("addr:state")
        ]

        address = ", ".join(
            part for part in address_parts if part
        )

        if not address:
            address = f"{city_name}, India"

        categories = [
            tags.get("tourism", ""),
            tags.get("historic", "")
        ]

        place = {
            "name": name,
            "address": address,
            "latitude": latitude,
            "longitude": longitude,
            "categories": categories
        }

        places.append(place)

        # Save place in SQLite
        db.add(models.TouristPlace(
            city=city_name,
            category=category,
            name=name,
            address=address,
            latitude=latitude,
            longitude=longitude,
            categories=json.dumps(categories)
        ))

    # STEP 4: Save all fetched places
    if places:

        try:
            db.commit()

            print(
                f"Saved {len(places)} places in SQLite cache"
            )

        except Exception as e:

            db.rollback()

            print("Database cache save failed:", repr(e))

            raise HTTPException(
                status_code=500,
                detail="Places were fetched but could not be saved in the database."
            )

    return {
        "city": city_name,
        "total_places": len(places),
        "places": places,
        "source": "OpenStreetMap API"
    }


# Get weather information using Open-Meteo
@app.get("/api/weather")
def get_weather(city: str):

    lat, lon = get_city_coordinates(city)

    url = "https://api.open-meteo.com/v1/forecast"

    params = {
        "latitude": lat,
        "longitude": lon,
        "current": (
            "temperature_2m,"
            "relative_humidity_2m,"
            "apparent_temperature,"
            "precipitation,"
            "wind_speed_10m"
        )
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=15
        )

        response.raise_for_status()

        data = response.json()

        return {
            "city": city,
            "weather": data["current"]
        }

    except requests.RequestException as e:

        print("Weather Error:", repr(e))

        raise HTTPException(
            status_code=502,
            detail="Unable to fetch weather information"
        )
