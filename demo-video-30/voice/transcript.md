# ProVision 2.0 · Narration

## 00:00  Opening

Fifteen hubs. Twenty-two corridors. One question. What's the most cost-effective way to move construction materials across Mindanao? Introducing ProVision 2.0, a construction supply network mapping system.

## 00:13  The problem

Imagine you're dispatching a truck to restock a branch in Butuan. The nearest supplier might seem like the obvious choice. But what happens when the truck needs two trips, or a road fee suddenly goes up? Let's use ProVision to choose a route, compare trucks, and see what changes the cost.

## 00:31  The network

Our network covers mainland Mindanao. It connects three suppliers, five branches, three depots, and four project sites. These fifteen facilities form the vertices of a weighted, undirected graph. Each road corridor is an edge. We can travel in either direction, and its weight represents the estimated cost per ton. An adjacency list stores each hub's direct connections, so we can quickly find its neighbors.

## 00:57  Explore the map

Let's start with Find a hub. We can search by facility name or city. Select a result to locate it on the map. Click a hub to inspect its location, materials, and stock capacity. The planner uses the hub's role to fill in the form. A supplier becomes our starting point, a depot becomes a stop, and a branch or project site becomes our destination. The layers let us switch between all corridors, the contracted network, and our route once we plan it.

## 01:25  The 3D map

Switch on 3D view. The map now shows a distinct building model for each type of facility. Drag to explore the network. Zoom in for a closer look at a hub. To inspect a location without the camera drifting, select Pause motion. Reset view brings the network back into frame.

## 01:43  Plan a delivery

Here's our order. Butuan Branch needs 20 tons of materials. Under From, choose Davao Main Supply. Leave the optional depot empty for now. Under To, select Branch, then Butuan Branch. Set the load to 20 tons. Choose the 10-wheeler and check the diesel price. The distances and rates here are sample estimates, so use the results for planning. Click Generate plan.

## 02:08  Dijkstra and the minimum heap

Watch the route draw across the map. We can use Replay to see it again. How did ProVision choose this path? Dijkstra's algorithm starts at Davao, with a cost of zero. It checks neighboring hubs. Whenever it finds a cheaper way to reach one, it updates the cost and remembers the previous hub. A custom minimum heap keeps the lowest cost at the top. This tells the algorithm which entry to examine next. Following those previous hubs back gives us our route. From Davao through Tagum to Butuan, 300 kilometers.

## 02:40  Delivery costs

Let's check the results. Our 10-wheeler carries fifteen tons per trip. With 20 tons to deliver, we need two trips, each taking one driving day. The estimated total is about ₱22,886. The colored bar separates fuel, crew, maintenance, and road fees. Using contracted corridors alone raises the route's weight per ton by about 55%. The table below breaks down the cost of each leg.

## 03:08  Compare trucks and suppliers

Could another truck do better? Turn on Recommend truck and generate the plan again. ProVision compares all three trucks and ranks them by estimated order cost. A trailer can carry the full load in one trip, bringing the estimate down to ₱15,200. Select Use this truck to apply the recommendation. Check the supplier tip, too. Select Use it to switch to a cheaper source.

## 03:33  Change the rates

Let's return to our original 10-wheeler. Under Trucks, we can edit capacity and maintenance. Correct any invalid value to enable Generate plan. Crew pay covers wages and allowances. Maintenance compares rates per kilometer. Now open Tolls and fees. Filter for Tagum and raise the 10-wheeler fee on the corridor to Butuan. Generate the plan again. Watch what happens. The truck now goes through Valencia and Cagayan de Oro. It travels 465 kilometers to avoid that expensive corridor. Reset tables restores the starting rates.

## 04:10  Project site delivery

Now let's deliver to a construction site. Keep Davao as the supplier and select Valencia Depot. Choose Project site, then Surigao Project Site. Generate the plan. ProVision routes the truck to the depot first, then on to the site.

## 04:25  Kruskal and union-find

What if we need to connect every facility at the lowest combined cost? Switch to Contracted network and open Network plan. Press Play to watch Kruskal's algorithm consider the corridors from lowest to highest weight. A structure called union-find tracks connected groups. Each hub starts in its own group. When a corridor links two groups, we merge them. If both ends already belong to the same group, the corridor would form a cycle, so we skip it. Press Stop and move the slider to review each step. The final minimum spanning tree connects fifteen hubs with fourteen corridors.

## 05:00  Hash table

Remember our search for Davao Main Supply? Open Under the hood to see the hash table behind it. A hash function converts each name into a bucket number. Davao Main Supply and General Santos Supply Yard both land in bucket 8. That's a collision. ProVision handles it through separate chaining. A linked list connects the entries in that bucket, so we can check each name until we find a match. The chart shows how many keys each bucket holds.

## 05:28  Data and exports

Under Data files, inspect the facilities, corridors, and rates behind the calculations. Python and Streamlit power the dashboard. Folium draws the 2D map. MapLibre and deck.gl render the 3D view. Download the delivery plan, contracted network, and rate tables as CSV files. Clear route removes the result and keeps our inputs.

## 05:50  Closing

From one delivery to an entire network, ProVision puts data structures to work. ProVision 2.0. Mindanao Construction Supply Network Mapping System.
